/* VInt music clock. The 68000 programs FM while holding the Z80 bus.
   The Z80 exclusively owns the PSG and drains one small packet per tick. */
#include "../build/score.h"
#define BUS REG16(0xa11100)
#define RESET_Z80 REG16(0xa11200)
#define MAIL ((volatile u8 *)0xa00100)
#define YM ((volatile u8 *)0xa04000)

volatile u16 song_request, song_id, song_tick, song_loops, audio_paused;
volatile u16 presenting;
static u16 clock_fraction, drum_volume;

/* No external Z80 assembler needed. DI, then wait for count at $0100.
   Only Z80-local RAM and the PSG are accessed, even during ROM DMA. */
static const u8 psg_worker[]={
    0xf3,                 /* di */
    0x11,0x11,0x7f,       /* ld de,$7f11 */
    0x21,0x00,0x01,       /* wait: ld hl,$0100 */
    0x7e,0xb7,0x28,0xf9,  /* ld a,(hl) / or a / jr z,wait */
    0x47,                 /* ld b,a */
    0x23,0x7e,0x12,       /* send: inc hl / ld a,(hl) / ld (de),a */
    0x10,0xfb,            /* djnz send */
    0xaf,0x32,0x00,0x01,  /* xor a / ld ($0100),a */
    0x18,0xed             /* jr wait */
};

static void acquire(void){
    BUS=0x100;
    while(BUS&0x100){}
}
static void ym(int port,u8 reg,u8 value){
    while(YM[0]&128){}
    YM[port]=reg;
    while(YM[0]&128){}
    YM[port+1]=value;
}
static void channel(int ch,u8 reg,u8 value){
    ym(ch<3?0:2,reg+ch%3,value);
}
static const u8 keys[]={0,1,2,4,5,6}, pan[]={192,192,128,64,192};
/* Algorithm 4: two modulator/carrier pairs. Hardware slot order is 1,3,2,4.
   Multipliers, levels and decay rates for brass, bass, two clavs and kick. */
static const u8 patches[5][12]={
    {2,3,1,1, 32,42,22,30, 12,15,8,11},
    {1,2,1,1, 26,40,16,27, 14,14,8,12},
    {3,2,1,2, 29,38,32,40, 17,16,15,16},
    {2,4,1,2, 32,44,34,42, 17,17,15,16},
    {2,5,1,1, 12,24,13,27, 27,29,21,23}
};
static void init_audio(void){
    BUS=0x100;
    RESET_Z80=0x100;
    while(BUS&0x100){}
    for(unsigned i=0;i<sizeof psg_worker;i++)REG8(0xa00000+i)=psg_worker[i];
    MAIL[0]=0;
    /* Reassert reset so the worker starts at address zero. */
    RESET_Z80=0;
    for(volatile int i=0;i<64;i++){}
    RESET_Z80=0x100;
    while(BUS&0x100){}
    ym(0,0x22,0);ym(0,0x27,0);ym(0,0x2b,0);
    for(int i=0;i<6;i++)ym(0,0x28,keys[i]);
    for(int ch=0;ch<5;ch++){
        const u8 *p=patches[ch];
        channel(ch,0xb0,0x14);
        channel(ch,0xb4,pan[ch]);
        for(int op=0;op<4;op++){
            int off=4*op;
            channel(ch,0x30+off,p[op]);
            channel(ch,0x40+off,p[4+op]);
            channel(ch,0x50+off,0x1f);
            channel(ch,0x60+off,p[8+op]);
            channel(ch,0x70+off,ch<2?4:13);
            channel(ch,0x80+off,ch<2?0x5e:0xaf);
            channel(ch,0x90+off,0);
        }
    }
    MAIL[1]=0x9f;MAIL[2]=0xbf;MAIL[3]=0xdf;MAIL[4]=0xff;MAIL[0]=4;
    song_request=4;
    BUS=0;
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
    drum_volume=(step&3)==2?7:12;
}

/* Run exactly once per display period. During presentation the caller defers
   this work until after the time-critical map and sprite transfers. */
void audio_frame(void){
    if(paused&&audio_paused)return;
    acquire();
    if(paused!=audio_paused){
        for(int i=0;i<5;i++)channel(i,0xb4,paused?0:pan[i]);
        audio_paused=paused;
    }
    if(paused){
        MAIL[1]=0x9f;MAIL[2]=0xbf;MAIL[3]=0xdf;MAIL[4]=0xff;MAIL[0]=4;
        BUS=0;
        return;
    }
    if(song_request){
        song_id=song_request-1;song_request=0;
        song_tick=song_loops=clock_fraction=0;
    }
    int len=tempo[song_id],pos=song_tick;
    int count=0;
    /* Normalize the score to 60 ticks per second on PAL too. */
    clock_fraction+=60;
    while(clock_fraction>=hz){
        clock_fraction-=hz;
        if(pos%len==0){
            play_step(pos/len);
            MAIL[++count]=0xe4+((pos/len&3)==2);
        }
        if(++pos==64*len){pos=0;song_loops++;}
    }
    song_tick=pos;
    MAIL[++count]=0xf0|drum_volume;
    if(drum_volume<15)drum_volume++;
    if(state==3){
        int period=800-absn(speed)*35;
        MAIL[++count]=0xa0|(period&15);MAIL[++count]=period>>4;MAIL[++count]=0xbb;
    }else MAIL[++count]=0xbf;
    if(sfx_timer){
        MAIL[++count]=0x80|(sfx_period&15);MAIL[++count]=sfx_period>>4;MAIL[++count]=0x94;
        sfx_timer--;
    }else MAIL[++count]=0x9f;
    MAIL[0]=count;
    BUS=0;
}
