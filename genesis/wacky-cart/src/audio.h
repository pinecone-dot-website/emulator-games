/* Sound. The Z80 driver (tools/z80.py) owns the YM2612: it plays DAC drum samples from
   Z80 RAM and applies FM register writes that the 68000 queues here. The 68000 holds the
   Z80 bus only to copy the queue, and writes the PSG (engine, effects) itself, so the
   Z80 never touches the 68000 bus and DMA can start at any time. */
#include "../build/score.h"
#include "../build/sound.h"
#define BUS REG16(0xa11100)
#define RESET_Z80 REG16(0xa11200)
#define Z80 ((volatile u8 *)0xa00000)
#define PSG REG8(0xc00011)

volatile u16 song_request, song_id, song_tick, song_loops, audio_paused;
volatile u16 presenting;
static u16 clock_fraction;
/* FM writes staged in work RAM, then copied to the Z80 ring in one bus hold. */
static u8 fmq[96][3];
static u16 fmq_n, drum_request;

static void ym(int port,u8 reg,u8 value){
    if(fmq_n<96){u8 *q=fmq[fmq_n++];q[0]=port;q[1]=reg;q[2]=value;}
}
static void channel(int ch,u8 reg,u8 value){
    ym(ch<3?0:2,reg+ch%3,value);
}
static void acquire(void){
    BUS=0x100;
    while(BUS&0x100){}
}
/* Copy staged writes into the ring as space allows; returns with the bus released.
   Waits (rarely: only when a whole patch set is queued) while the Z80 drains it. */
static void flush_audio(void){
    u16 done=0;
    for(;;){
        acquire();
        u8 wr=Z80[Z80_WR],rd=Z80[Z80_RD];
        u8 room=(u8)(rd-wr-4)>>2;
        while(room--&&done<fmq_n){
            volatile u8 *e=&Z80[Z80_RING+wr];
            e[0]=fmq[done][0];e[1]=fmq[done][1];e[2]=fmq[done][2];
            wr+=4;done++;
        }
        Z80[Z80_WR]=wr;
        if(done==fmq_n&&drum_request){Z80[Z80_TRIG]=drum_request;drum_request=0;}
        BUS=0;
        if(done==fmq_n)break;
        for(volatile int i=0;i<200;i++){}
    }
    fmq_n=0;
}
static const u8 keys[]={0,1,2,4,5,6};
static void silence_psg(void){PSG=0x9f;PSG=0xbf;PSG=0xdf;PSG=0xff;}
/* Byte copy into Z80 RAM. Written in C (even with two pointers) gcc 16 strength-reduced
   it to move.b (a0)+,(0,a0,d0.l), and the 68000 forms that destination after the source's
   post-increment, so every byte landed one address high. The Makefile rejects that form. */
static void z80_copy(u16 addr,const u8 *src,u16 n){
    volatile u8 *dst=Z80+addr;
    n--;
    __asm__ volatile("1: move.b (%0)+,(%1)+\n\tdbra %2,1b":"+a"(src),"+a"(dst),"+d"(n)::"memory");
}
static void init_audio(void){
    /* Boot order: request the bus, release reset so writes land, copy the driver,
       samples and table byte by byte, then pulse reset to start the driver at $0000. */
    BUS=0x100;
    RESET_Z80=0x100;
    while(BUS&0x100){}
    z80_copy(0,z80_driver,sizeof z80_driver);
    z80_copy(Z80_SAMPLES,z80_samples,sizeof z80_samples);
    z80_copy(Z80_TABLE,z80_table,sizeof z80_table);
    Z80[Z80_WR]=0;Z80[Z80_RD]=0;Z80[Z80_TRIG]=0;
    RESET_Z80=0;
    for(volatile int i=0;i<64;i++){}
    RESET_Z80=0x100;
    BUS=0;
    silence_psg();
    /* The Z80 reset also reset the YM2612; program it through the queue. */
    ym(0,0x22,0x0a);                      /* LFO on, about 5.6 Hz, for the lead's vibrato */
    for(int i=0;i<6;i++)ym(0,0x28,keys[i]);
    ym(2,0xb6,0xc0);                      /* DAC channel: both speakers */
    for(int ch=0;ch<5;ch++){
        const u8 *p=patches[ch];
        channel(ch,0xb0,p[0]);
        channel(ch,0xb4,p[1]);
        for(int r=0;r<6;r++)for(int slot=0;slot<4;slot++)channel(ch,0x30+r*16+slot*4,p[2+r*4+slot]);
        channel(ch,0x90,0);channel(ch,0x94,0);channel(ch,0x98,0);channel(ch,0x9c,0);
        flush_audio();
    }
    song_request=4;
}

static void play_step(int step){
    for(int ch=0;ch<5;ch++){
        int n=score[song_id][step][ch];
        if(n==255)continue;
        ym(0,0x28,keys[ch]);
        if(n){
            u16 pitch=freq[n];
            channel(ch,0xa4,pitch>>8);
            channel(ch,0xa0,pitch);
            ym(0,0x28,0xf0|keys[ch]);
        }
    }
    if(drums[song_id][step])drum_request=drums[song_id][step];
}

/* PSG: channel 0 effects, channel 1 tyre squeal, noise tracks channel 2 for the engine. */
static void psg_tone(int ch,u16 period,u16 volume){
    PSG=0x80|(ch<<5)|(period&15);PSG=(period>>4)&63;
    PSG=0x90|(ch<<5)|volume;
}
static void psg_frame(void){
    if(paused){silence_psg();return;}
    if(state>=3){
        /* Engine: periodic noise clocked by channel 2, so its pitch follows speed;
           channel 2 itself stays silent. Idle burble at rest, a rising snarl at speed. */
        u16 s=absn(speed);
        u16 period=160-s*8-((ticks>>1)&3);
        PSG=0xc0|(period&15);PSG=(period>>4)&63;PSG=0xdf;
        PSG=0xe3;PSG=0xf0|(s>10?4:s>4?5:6);
        if(spin)psg_tone(1,40+((ticks*3)&31),6);
        else PSG=0xbf;
    }else{PSG=0xdf;PSG=0xff;PSG=0xbf;}
    if(sfx_timer){psg_tone(0,sfx_period,4);sfx_timer--;}
    else PSG=0x9f;
}

/* Run exactly once per display period. During presentation the caller defers
   this work until after the time-critical map and sprite transfers. */
void audio_frame(void){
    psg_frame();
    if(paused&&audio_paused)return;
    if(paused!=audio_paused){
        static const u8 pans[6]={0xc3,0xc0,0x80,0x40,0x43,0xc0};
        for(int i=0;i<5;i++)channel(i,0xb4,paused?0:pans[i]);
        ym(2,0xb6,paused?0:0xc0);
        audio_paused=paused;
    }
    if(paused){flush_audio();return;}
    if(song_request){
        song_id=song_request-1;song_request=0;
        song_tick=song_loops=clock_fraction=0;
    }
    int len=tempo[song_id],pos=song_tick;
    /* Normalize the score to 60 ticks per second on PAL too. */
    clock_fraction+=60;
    while(clock_fraction>=hz){
        clock_fraction-=hz;
        if(pos%len==0)play_step(pos/len);
        if(++pos==64*len){pos=0;song_loops++;}
    }
    song_tick=pos;
    if(fmq_n||drum_request)flush_audio();
}
