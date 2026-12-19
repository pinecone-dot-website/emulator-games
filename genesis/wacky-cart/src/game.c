/* Wacky Cart: freestanding 68000 game. VDP transfers occur at vblank, except bank loads,
   which run with the display off. a4/a5 are reserved for the H-interrupt (see start.S). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned long u32;
typedef signed long s32;
#include "../build/assets.h"
#define REG16(a) (*(volatile u16 *)(a))
#define REG32(a) (*(volatile u32 *)(a))
#define REG8(a) (*(volatile u8 *)(a))
#define CTRL REG16(0xc00004)
#define DATA REG16(0xc00000)
#define UP 1
#define DOWN 2
#define LEFT 4
#define RIGHT 8
#define B 16
#define C 32
#define A 64
#define START 128
#define SAT 0xd800
#define PLANE 0xc000
#define PLANE_B 0xe000
#define HSCROLL 0xd000
#define LINE3 0x6000
#define FLOOR_TILE (1|LINE3)
volatile u32 frame_count;
u32 ticks, rendered, race_time, best_time[3];
u16 new_best, hz, lap_notice, lap, steering;
#define TRACKS 3
volatile u16 state, paused, sfx_timer, sfx_period;
u16 driver, track_id, buttons, countdown, place, wrong_way, spin;
volatile s16 speed;
s16 heading;
struct Racer { s16 x,y,angle,progress,sector,wp,spin; u16 driver; };
struct Racer racers[4];
u16 screen[64*32], sprites[80*4], depths[40];
u16 sprite_count, road_phase, on_oil, slide_heading;
volatile u16 held, edges;
#define MOON_ANGLE 200
#define SUN_ANGLE 96
/* The closest kart size streams into per-rival slots in the unused window name table. */
#define BIG_VRAM 0xf000
#define BIG_TILE (BIG_VRAM/32)
u16 big_shown[3], big_upload[3]; /* driver*5+view+1 shown/queued per slot; 0 = none */
/* Pattern bank in VRAM: 0 none yet, 1 title, 2 menus, 3 race; scenery holds track+1. */
u16 bank, scenery;
/* H-interrupt program: VInt loads a4 from hint_table, a ROM list of (CRAM command,
   colour) events, one every second line (start.S). */
const u16 *hint_table;
u16 raster_mode;            /* 0 off (title), 1 menus, 2+track racing */
volatile u16 floor_phase;
u16 menu_scroll, cloud_drift;
static const char *const names[]={"DUSTY RHINESTONE","JEFF","KIP","BONNIE BRUISER"};
static const char *const bios[]={"THE RHINESTONE COWBOY","JUST A REGULAR SKELETON","TINY. FAST. ANGRY.","NO BRAKES. NO PROBLEM."};
extern void enable_interrupts(void);
static int absn(int n){return n<0?-n:n;}
/* 68000 hardware multiply/divide; gcc otherwise calls libgcc for int arithmetic. */
static inline s32 muls(s16 a,s16 b){s32 r=a;__asm__("muls.w %1,%0":"+d"(r):"dmi"(b));return r;}
static inline u32 mulu(u16 a,u16 b){u32 r=a;__asm__("mulu.w %1,%0":"+d"(r):"dmi"(b));return r;}
static inline s16 divs(s32 n,s16 d){__asm__("divs.w %1,%0":"+d"(n):"dmi"(d));return (s16)n;}
static inline u16 divu(u32 n,u16 d){__asm__("divu.w %1,%0":"+d"(n):"dmi"(d));return (u16)n;}
static inline u16 modu(u32 n,u16 d){__asm__("divu.w %1,%0\n\tswap %0":"+d"(n):"dmi"(d));return (u16)n;}
/* Mask the H-interrupt (level 4) while the main program owns the VDP control port. */
static u16 saved_sr;
static inline void vdp_lock(void){u16 sr;__asm__ volatile("move.w %%sr,%0\n\tori.w #0x0400,%%sr":"=d"(sr)::"memory");saved_sr=sr;}
static inline void vdp_unlock(void){u16 sr=saved_sr;__asm__ volatile("move.w %0,%%sr"::"d"(sr):"memory");}
#include "audio.h"
static int clamp(int n,int lo,int hi){return n<lo?lo:n>hi?hi:n;}
static u32 vram(u16 a){return 0x40000000UL|((u32)(a&0x3fff)<<16)|(a>>14);}
static void transfer(const void *src,u32 dest,u16 words){
    u32 s=(u32)src>>1;
    CTRL=0x9300|(words&255); CTRL=0x9400|(words>>8);
    CTRL=0x9500|(s&255); CTRL=0x9600|((s>>8)&255); CTRL=0x9700|((s>>16)&127);
    /* Two word writes, with the low command word sourced from work RAM. */
    u32 command=dest|0x80;
    volatile u16 low=command;
    CTRL=command>>16;CTRL=low;
}
/* VRAM DMA from anywhere in the 4 MB cartridge: a source may not cross a 128 KB
   boundary, so split the transfer there. */
static void dma(const void *src,u16 addr,u16 words){
    u32 s=(u32)src;
    u32 room=(0x20000-(s&0x1ffff))>>1;
    if(words>room){
        transfer(src,vram(addr),room);
        src=(const u8 *)src+room*2;addr+=room*2;words-=room;
    }
    transfer(src,vram(addr),words);
}
static u16 colours[64];
static void palette(void){
    if(!state){
        u16 phase=(frame_count>>2)&15;
        for(int i=0;i<64;i++){
            u16 colour=title_palette[i];
            if(i>=6&&i<=10&&phase==i-6)colour=0xeee;
            if(i==61 && phase<4)colour=0xeee;
            colours[i]=colour;
        }
        return;
    }
    for(int c=0;c<16;c++)colours[c]=race_line0[c];
    if(state>=3){
        for(int c=0;c<16;c++){colours[16+c]=kart_lines[0][c];colours[32+c]=kart_lines[1][c];colours[48+c]=track_line3[track_id][c];}
        colours[2]=DASH_TOP_COLOUR;
        /* Moonlight Mile's twinkling stars: spare entries 14-15 of lines 1-2, out of phase. */
        if(track_id==1){
            static const u16 twinkle[8]={0x0222,0x0444,0x0888,0x0ccc,0x0eee,0x0ccc,0x0888,0x0444};
            for(int k=0;k<4;k++)colours[16+(k>>1)*16+14+(k&1)]=twinkle[((ticks>>3)+k*3)&7];
        }
        return;
    }
    /* Driver select: lines 1-2 hold the faces, line 3 the selected driver's colours. */
    for(int p=1;p<4;p++)for(int c=0;c<16;c++)
        colours[p*16+c]=state==1&&p<3?face_palettes[p-1][c]:driver_palettes[driver][c];
}
/* Called from VInt before the first visible line: advance the road stripes at the
   display rate, independent of how fast the world is drawn, and pick the program. */
void raster_vint(void){
    if(raster_mode<2){hint_table=raster_menu;return;}
    if(state==3&&!paused&&!countdown)floor_phase+=speed;
    hint_table=raster_rom[raster_mode-2][floor_phase&255];
}
static void fill_vram(u16 addr,u16 words,u16 value){
    REG32(0xc00004)=vram(addr);
    for(u16 i=0;i<words;i++)DATA=value;
}
/* Load a pattern bank and its plane B with the display off. */
static void load_bank(u16 want){
    vdp_lock();
    CTRL=0x8134;
    if(want!=bank){
        if(want==1){
            dma(title_tiles,0,sizeof title_tiles/2);
            dma(city_map,PLANE_B,64*28);
        }else if(want==2){
            dma(menu_tiles,0,MENU_TILE_COUNT*16);
            /* Plane B: a 2x2-tile chequer over the raster gradient, scrolled diagonally. */
            REG32(0xc00004)=vram(PLANE_B);
            for(int y=0;y<32;y++)for(int x=0;x<64;x++)DATA=y<3||(y>=25&&y<28)?1:PATTERN_TILE+(y&1)*2+(x&1);
        }else{
            dma(race_tiles,0,RACE_TILE_COUNT*16);
            fill_vram(PLANE_B,64*32,0);
            scenery=0;
        }
        bank=want;
        for(int k=0;k<3;k++)big_shown[k]=0;
    }
    if(want==3&&scenery!=track_id+1){
        const u16 (*runs)[3]=scenery_runs[track_id];
        for(int r=0;r<4&&runs[r][2];r++)dma(scenery_tiles[track_id]+runs[r][1]*8,runs[r][0]*32,runs[r][2]*16);
        dma(scenery_map[track_id],PLANE_B+5*128,7*64);
        scenery=track_id+1;
    }
    vdp_unlock();
}
static void init_video(void){
    /* H40, H-interrupt every second line (enabled per scene in register 0),
       per-cell horizontal scroll, planes 64x32. */
    static const u16 regs[]={0x8004,0x8134,0x8230,0x833c,0x8407,0x856c,0x8600,0x8700,0x8800,0x8900,0x8a01,0x8b02,0x8c81,0x8d34,0x8e00,0x8f02,0x9001,0x9100,0x9200,0x9300,0x9400,0x9500,0x9600,0x9700};
    (void)CTRL;
    for(int i=0;i<24;i++)CTRL=regs[i];
    REG32(0xc00004)=vram(0);for(int i=0;i<16384;i++)REG32(0xc00000)=0;
    REG32(0xc00004)=0x40000010UL;for(int i=0;i<40;i++)DATA=0;
    load_bank(1);
    palette();
    transfer(colours,0xc0000000UL,64);
    init_audio();
    REG8(0xa10009)=0x40;
    CTRL=0x8174;enable_interrupts();
}
static u16 read_pad(void){
    REG8(0xa10003)=0x40;__asm__ volatile("nop\n\tnop");
    u16 v=REG8(0xa10003)&63;
    REG8(0xa10003)=0;__asm__ volatile("nop\n\tnop");
    v|=(REG8(0xa10003)&48)<<2;
    REG8(0xa10003)=0x40;
    return (~v)&255;
}
/* Sample every VInt, including the ones spent drawing a slow corner. */
void sample_pad(void){
    u16 next=read_pad();
    edges|=next&~held;
    held=next;
}
static u16 take_buttons(void){
    __asm__ volatile("move.w #0x2700,%%sr" ::: "memory");
    buttons=held;
    u16 pressed=edges;
    edges=0;
    enable_interrupts();
    return pressed;
}
static u16 text_attr;   /* OR-ed into text: priority and palette line */
static void fill(int x,int y,int w,int h,u16 t){
    u16 *row=&screen[(y<<6)+x];
    for(int j=0;j<h;j++,row+=64)for(int i=0;i<w;i++)row[i]=t;
}
static void text(int x,int y,const char *s){u16 *o=&screen[(y<<6)+x];while(*s && x++<40)*o++=(16+(*s++-32))|text_attr;}
static void center(int y,const char *s){int n=0;while(s[n])n++;text((40-n)>>1,y,s);}
static void digit(int x,int y,int n){screen[(y<<6)+x]=(16+'0'-32+n)|text_attr;}
static void sprite(int x,int y,int cols,int rows,int tile,int pal){
    if(sprite_count>=79||x<=-cols*8||x>=320||y<=-rows*8||y>=224)return;
    u16 *s=&sprites[sprite_count++<<2];
    s[0]=y+128;s[1]=((cols-1)<<10)|((rows-1)<<8)|sprite_count;
    s[2]=(state<3?0x8000:0)|(pal<<13)|tile;s[3]=x+128;
}
static void finish_sprites(void){
    if(sprite_count)sprites[(sprite_count-1)*4+1]&=0xff00;
    else for(int i=0;i<4;i++)sprites[i]=0;
}
static void card(int i){
    /* NES-style select card: a framed close-up with the short name underneath. */
    static const char *const labels[]={"DUSTY","JEFF","KIP","BONNIE"};
    int x0=i*10,on=i==driver,f=on?FRAME_ON:FRAME_OFF,n=0;
    screen[5*64+x0]=f;screen[5*64+x0+9]=f|0x0800;screen[14*64+x0]=f|0x1000;screen[14*64+x0+9]=f|0x1800;
    for(int k=1;k<9;k++){screen[5*64+x0+k]=f+1;screen[14*64+x0+k]=(f+1)|0x1000;}
    for(int k=6;k<14;k++){screen[k*64+x0]=f+2;screen[k*64+x0+9]=(f+2)|0x0800;}
    for(int t=0;t<64;t++)screen[(6+t/8)*64+x0+1+t%8]=face_map[i][t];
    while(labels[i][n])n++;
    int x=x0+(10-n)/2;
    if(on)text_attr=3<<13;
    text(x,16,labels[i]);
    text_attr=0;
}
static int solid(int x,int y){
    if(x<0||y<0||x>=8192||y>=4096)return 1;
    int c=tracks[track_id].map[(y>>8)*32+(x>>8)];
    if(c<3)return c;
    int u=x&255,v=y&255;
    switch((c-3)>>1){case 0:return u+v<256;case 1:return u+v>256;case 2:return u>v;default:return u<v;}
}
static int sector(int x,int y){
    int ix=clamp(x>>8,0,31),iy=clamp(y>>8,0,15);
    int s=tracks[track_id].sectors[iy*32+ix];
    if(s!=255)return s;
    /* Open halves of slanted cells borrow a neighbouring road sector. */
    if(!solid(x,y))for(int dy=-1;dy<=1;dy++)for(int dx=-1;dx<=1;dx++){
        int nx=ix+dx,ny=iy+dy;
        if(nx>=0&&nx<32&&ny>=0&&ny<16){s=tracks[track_id].sectors[ny*32+nx];if(s!=255)return s;}
    }
    return -1;
}
static void effect(int period,int duration){sfx_period=period;sfx_timer=duration;}
static void update_progress(int i){
    struct Racer *r=&racers[i];int s=sector(r->x,r->y),n=tracks[track_id].nsec;
    if(s<0)return;
    int delta=s-r->sector;
    if(delta>n/2)delta-=n;
    if(delta<-n/2)delta+=n;
    if(absn(delta)<n/4){
        int before=r->progress;
        r->progress+=delta;
        if(i==0&&delta){wrong_way=delta<0?120:0;if(delta>0&&before>=0&&before/n!=r->progress/n){
            lap_notice=90;effect(140,24);
        }}
    }
    r->sector=s;
}
static void start_race(void){
    const struct Track *t=&tracks[track_id];
    for(int i=0;i<4;i++){
        struct Racer *r=&racers[i];
        r->x=i?t->grid[i-1][0]:t->px;r->y=i?t->grid[i-1][1]:t->py;
        r->angle=192;r->wp=0;r->spin=0;r->driver=(driver+i)%4;
        r->sector=sector(r->x,r->y);r->progress=r->sector-t->nsec;
    }
    road_phase=on_oil=0;
    ticks=race_time=0;lap=1;lap_notice=new_best=steering=0;
    heading=192;speed=0;spin=0;wrong_way=0;place=4;countdown=240;paused=0;state=3;
    song_request=track_id+1;
    effect(420,15);
}
static void race_tick(void){
    const struct Track *t=&tracks[track_id];struct Racer *p=&racers[0];
    if(paused||state==4)return;
    if(countdown){countdown--;if(countdown%60==0)effect(countdown?420:180,20);return;}
    race_time++;
    steering=buttons&(LEFT|RIGHT);
    if(lap_notice)lap_notice--;
    if(wrong_way)wrong_way--;
    if(spin){
        spin--;heading=(heading+4)&255;
        if(!(spin&3)&&absn(speed)>4)speed+=speed<0?1:-1;
    }
    else{
        if(buttons&LEFT)heading=(heading-2)&255;
        if(buttons&RIGHT)heading=(heading+2)&255;
        if(buttons&(DOWN|B)){if(speed>-6 && !(ticks&1))speed--;}
        else if(buttons&(UP|A)){if(speed<14 && !(ticks&3))speed++;}
        else if(!(ticks&7)){if(speed>0)speed--;else if(speed<0)speed++;}
    }
    p->angle=heading;
    int travel=spin?slide_heading:heading;
    road_phase+=speed;
    int dx=((s16)sine[(travel+64)&255]*speed)>>8,dy=((s16)sine[travel]*speed)>>8;
    int radius=36;
    if(!solid(p->x+dx+(dx<0?-radius:radius),p->y))p->x+=dx;
    else if(speed){speed-=speed/4;effect(750,4);}
    if(!solid(p->x,p->y+dy+(dy<0?-radius:radius)))p->y+=dy;
    else if(speed){speed-=speed/4;effect(750,4);}
    int oil=0;
    for(int k=0;k<2;k++)if(absn(p->x-t->oil[k][0])<55&&absn(p->y-t->oil[k][1])<55)oil=1;
    if(oil&&!on_oil&&!spin&&speed){
        slide_heading=heading;spin=128;effect(900,40);
    }
    on_oil=oil;
    update_progress(0);
    for(int i=1;i<4;i++){
        struct Racer *r=&racers[i];int lane=(i==1?60:i==2?-60:0);
        int tx=t->wp[r->wp][0]+lane,ty=t->wp[r->wp][1]+lane;
        int vx=tx-r->x,vy=ty-r->y;
        int pace=10-(i==3)+((ticks/120+i)%3==0);
        if(r->progress>p->progress+6)pace--;
        if(r->progress<p->progress-6)pace++;
        if(r->spin){r->spin--;pace=2;r->angle=(r->angle+8)&255;}
        else {r->angle=absn(vx)<16?(vy>0?64:192):absn(vy)<16?(vx>0?0:128):vx>0?(vy>0?32:224):(vy>0?96:160);}
        if(absn(vx)>16&&absn(vy)>16)pace=pace*3/4;
        r->x+=clamp(vx,-pace,pace);r->y+=clamp(vy,-pace,pace);
        if(absn(vx)<=pace&&absn(vy)<=pace)r->wp=(r->wp+1)%t->count;
        for(int k=0;k<2;k++)if(!r->spin&&absn(r->x-t->oil[k][0])<28&&absn(r->y-t->oil[k][1])<28)r->spin=60;
        if(absn(p->x-r->x)<70&&absn(p->y-r->y)<70&&absn(speed)>5){speed/=2;effect(600,8);}
        update_progress(i);
    }
    place=1;for(int i=1;i<4;i++)if(racers[i].progress>p->progress)place++;
    lap=clamp(p->progress/t->nsec+1,1,3);
    if(p->progress>=3*t->nsec){
        state=4;effect(100,90);
        if(!best_time[track_id] || race_time<best_time[track_id]){
            best_time[track_id]=race_time;new_best=1;
        }
    }
}

/* Keep times as raw display ticks, converting only when drawing the HUD. */
static void timer(int x,int y,u32 duration){
    if(duration>359999UL)duration=359999UL;
    u16 seconds=divu(duration,hz),frac=modu(duration,hz);
    u16 minutes=divu(seconds,60),sec=seconds-minutes*60,cs=divu(mulu(frac,100),hz);
    text(x,y,"00:00.00");
    digit(x,y,minutes/10);digit(x+1,y,minutes%10);
    digit(x+3,y,sec/10);digit(x+4,y,sec%10);
    digit(x+6,y,cs/10);digit(x+7,y,cs%10);
}
static void menu(void){
    if(!state){
        for(int y=0;y<28;y++)for(int x=0;x<40;x++)screen[y*64+x]=title_map[y*40+x];
        return;
    }
    /* Clear middle over the moving chequer; black bars with flag bands top and bottom. */
    fill(0,0,40,3,1);fill(0,3,40,21,0);fill(0,25,40,3,1);
    fill(0,3,40,1,CHECK_TILE);fill(0,24,40,1,CHECK_TILE);
    if(state==1){
        center(1,"CHOOSE YOUR DRIVER");for(int i=0;i<4;i++)card(i);
        text_attr=3<<13;center(18,names[driver]);text_attr=0;
        center(20,bios[driver]);
        center(22,"LEFT / RIGHT TO CHOOSE");center(26,"A OR START TO CONTINUE");
    }else{
        center(1,"CHOOSE YOUR TRACK");
        for(int i=0;i<TRACKS;i++){
            int x=3+13*i;
            int f=i==track_id?FRAME_ON:FRAME_OFF;
            for(int k=0;k<8;k++){
                screen[7*64+x+k]=f+1;screen[12*64+x+k]=(f+1)|0x1000;
                for(int r=0;r<4;r++)screen[(8+r)*64+x+k]=preview_menu[i]+r*8+k;
            }
            for(int r=8;r<12;r++){
                screen[r*64+x-1]=f+2;screen[r*64+x+8]=(f+2)|0x0800;
            }
            screen[7*64+x-1]=f;screen[7*64+x+8]=f|0x800;
            screen[12*64+x-1]=f|0x1000;screen[12*64+x+8]=f|0x1800;
            digit(x+3,5,i+1);
        }
        center(14,tracks[track_id].name);center(16,tracks[track_id].desc);
        if(best_time[track_id]){text(13,19,"BEST");timer(18,19,best_time[track_id]);}
        else center(19,"THREE LAPS / THREE RIVALS");
        center(22,"LEFT / RIGHT TO CHOOSE");center(26,"A OR START TO RACE   B DRIVERS");
    }
}
/* One eight-pixel column of plane A, rows 5-23 (lines 40-191), copied from the
   precomputed column for this horizon style, wall variant (8 = post) and height. */
static void column(int col,int h,int variant){
    const u16 *src=column_words[track_id==2][variant][h];
    u16 *out=&screen[5*64+col];
    #define ROW(r) out[(r)*64]=src[r];
    ROW(0)ROW(1)ROW(2)ROW(3)ROW(4)ROW(5)ROW(6)ROW(7)ROW(8)ROW(9)
    ROW(10)ROW(11)ROW(12)ROW(13)ROW(14)ROW(15)ROW(16)ROW(17)ROW(18)
    #undef ROW
}
/* March one ray through empty cells: ~60 cycles a step against ~200 for the C loop.
   Stops on the first non-empty cell (walls 1-2, diagonals 3+) or at 2048 (8 cells).
   tx/ty are unsigned: they stay below 2048 + 32767. Track borders are solid, so the
   map pointer never leaves the map. */
struct Ray { const u8 *m; u16 tx,ty,ix,iy; s16 sx,sy; u16 entry,side; };
static u8 march(struct Ray *r){
    const u8 *m=r->m;
    u16 tx=r->tx,ty=r->ty,ix=r->ix,iy=r->iy,entry=r->entry,side=r->side;
    s32 sx=r->sx,sy=r->sy;
    u8 cell;
    __asm__ volatile(
        "1:  move.b (%[m]),%[cell]\n"
        "    bne.s 4f\n"
        "    cmp.w %[ty],%[tx]\n"
        "    bcc.s 2f\n"
        "    move.w %[tx],%[en]\n"
        "    add.w %[ix],%[tx]\n"
        "    adda.w %[sx],%[m]\n"
        "    clr.w %[sd]\n"
        "    bra.s 3f\n"
        "2:  move.w %[ty],%[en]\n"
        "    add.w %[iy],%[ty]\n"
        "    adda.w %[sy],%[m]\n"
        "    moveq #1,%[sd]\n"
        "3:  cmp.w #2048,%[en]\n"
        "    bcs.s 1b\n"
        "    moveq #0,%[cell]\n"
        "4:\n"
        : [cell]"=&d"(cell),[m]"+a"(m),[tx]"+d"(tx),[ty]"+d"(ty),[en]"+d"(entry),[sd]"+d"(side)
        : [ix]"d"(ix),[iy]"d"(iy),[sx]"a"(sx),[sy]"a"(sy)
        : "cc");
    r->m=m;r->tx=tx;r->ty=ty;r->entry=entry;r->side=side;
    return cell;
}
static void draw_world(void){
    const u8 *map=tracks[track_id].map;
    s16 px=racers[0].x,py=racers[0].y;
    u16 fx=px&255,fy=py&255;
    const u8 *start=map+(py>>8)*32+(px>>8);
    int prev_h=0,prev_post=0,prev_variant=0;
    struct Ray r;
    for(int col=0;col<40;col++){
        u8 a=heading+ray_offsets[col];
        s16 dx=sine[(u8)(a+64)],dy=sine[a];
        r.m=start;r.sx=dx<0?-1:1;r.sy=dy<0?-32:32;
        r.ix=reciprocal[dx<0?-dx:dx];r.iy=reciprocal[dy<0?-dy:dy];
        r.tx=dx?mulu(dx<0?fx:256-fx,r.ix)>>8:32767;
        r.ty=dy?mulu(dy<0?fy:256-fy,r.iy)>>8:32767;
        r.entry=0;r.side=0;
        s16 dist=2048;int hit=0;u8 cell;
        while((cell=march(&r))){
            if(cell<3){dist=r.entry;hit=1;break;}
            /* Diagonal barrier: inside the solid half already, or crossing its face. */
            u16 idx=r.m-map;
            s16 cx=idx&31,cy=idx>>5;
            int kind=(cell-3)>>1;
            s16 u=px-(cx<<8),v=py-(cy<<8);
            s16 ex=u+(s16)(muls(dx,r.entry+1)>>8);
            s16 ey=v+(s16)(muls(dy,r.entry+1)>>8);
            int inside=kind==0?ex+ey<256:kind==1?ex+ey>256:kind==2?ex>ey:ex<ey;
            if(inside){dist=r.entry;hit=1;break;}
            s16 denom=kind<2?dx+dy:dx-dy;
            s16 numer=kind<2?256-u-v:v-u;
            u16 leave=r.tx<r.ty?r.tx:r.ty;
            if(denom&&absn(numer)<128*absn(denom)){
                s16 t=divs((s32)numer<<8,denom);
                if(t>=(s16)r.entry&&(u16)t<leave){dist=t;hit=1;r.side=2;break;}
            }
            /* Not hit: step out of this cell and keep marching. */
            if(r.tx<r.ty){r.entry=r.tx;r.tx+=r.ix;r.m+=r.sx;r.side=0;}
            else{r.entry=r.ty;r.ty+=r.iy;r.m+=r.sy;r.side=1;}
            if(r.entry>=2048){cell=0;break;}
        }
        s16 depth=muls(dist,ray_cos[col])>>8;
        depth=depth<16?16:depth>2048?2048:depth;
        depths[col]=depth;
        int h=hit?divu(22000,depth):0;
        if(h>90)h=90;else if(hit&&h<2)h=2;
        /* Material alternates per cell; shade by distance, one step darker on
           north/south faces so corners read without textures. */
        u16 idx=r.m-map;
        int mat=(cell>=3?(cell-3)&1:((idx&31)+(idx>>5))&1);
        int shade=depth<300?0:depth<620?1:depth<1050?2:3;
        if(r.side==1&&shade<3)shade++;
        /* World-anchored panels: where along the face the ray hit, in quarter cells. */
        if(hit&&r.side<2&&shade<3){
            s16 along=r.side?px+(s16)(muls(dx,dist)>>8):py+(s16)(muls(dy,dist)>>8);
            if(along&64)shade++;
        }
        int variant=mat*4+shade;
        /* Delay one column to see both neighbours before marking the near edge. */
        if(col)column(col-1,prev_h,prev_post||(prev_h>=32&&prev_h-h>=12)?8:prev_variant);
        prev_post=col&&h>=32&&h-prev_h>=12;
        prev_h=h;prev_variant=variant;
    }
    column(39,prev_h,prev_post?8:prev_variant);
}
static int project(int x,int y,int *sx,int *depth){
    s16 dx=clamp(x-racers[0].x,-16000,16000),dy=clamp(y-racers[0].y,-16000,16000);
    s16 co=sine[(heading+64)&255],si=sine[heading];
    s16 d=(muls(dx,co)+muls(dy,si))>>8;
    *depth=d;
    if(d<48)return 0;
    s16 across=(muls(dy,co)-muls(dx,si))>>8;
    if(across>d*2||across<-d*2)return 0;
    *sx=160+divs(muls(across,277),d);
    return *sx>-48&&*sx<368;
}
static void shadow(int cx,int y,int cols,int depth){
    /* A dark ellipse under the kart, clipped per column like the kart itself. */
    int left=cx-cols*4,tile=SHADOW_BASE+cols*(cols-1)/2;
    for(int c=0;c<cols;c++){
        int x=left+c*8,ray=clamp((x+4)>>3,0,39);
        if(x>=-7&&x<320&&depth<depths[ray]+24)sprite(x,y,1,1,tile+c,0);
    }
}
static void draw_karts(void){
    /* Nearest first: lower SAT index wins where sprites overlap. */
    int order[3]={1,2,3},ds[4]={0},xs[4]={0};
    for(int i=1;i<4;i++)if(!project(racers[i].x,racers[i].y,&xs[i],&ds[i]))ds[i]=32767;
    for(int i=0;i<3;i++)for(int j=i+1;j<3;j++)if(ds[order[j]]<ds[order[i]]){int k=order[i];order[i]=order[j];order[j]=k;}
    for(int k=0;k<3;k++){
        int i=order[k],depth=ds[i];if(depth==32767)continue;
        int size=clamp(divu(26000,depth)/8-1,0,5);
        int diff=(racers[i].angle-heading+16)&255,view=diff>>5;
        int flip=view>4;if(flip)view=8-view;
        u16 who=racers[i].driver;
        const struct Art *art=size<5?&kart_art[who][view][size]:0;
        struct Art big;
        if(size==5){
            /* Rival i owns slot i-1; queue an upload when it needs a different picture. */
            u16 key=who*5+view+1;
            if(big_shown[i-1]!=key)big_upload[i-1]=key;
            big.tile=BIG_TILE+(i-1)*24;big.width=48;big.rows=4;art=&big;
        }
        int ground=96+divu(22000,depth);
        int left=xs[i]-art->width/2,y=ground-art->rows*8,cols=art->width>>3;
        for(int c=0;c<cols;c++){
            int x=left+c*8,ray=clamp((x+4)/8,0,39);
            if(x>=-7&&x<320&&depth<depths[ray]+24){int tile=art->tile+(flip?cols-1-c:c)*art->rows;if(flip)tile|=0x0800;sprite(x,y,1,art->rows,tile,1+(who>>1));}
        }
        shadow(xs[i],ground-6,cols,depth);
    }
    for(int i=0;i<2;i++){
        int x,d;if(project(tracks[track_id].oil[i][0],tracks[track_id].oil[i][1],&x,&d)&&d<1500&&d<depths[clamp(x/8,0,39)]){
            int w=clamp(divu(5000,d),1,4);for(int c=0;c<w;c++)sprite(x-w*4+c*8,96+divu(22000,d),1,1,OIL_TILE+w*(w-1)/2+c,0);
        }
    }
}
static void celestial(void){
    /* Fixed in the world: 8 pixels per heading unit, matching the sky's scroll. */
    if(track_id==1){int d=((MOON_ANGLE-heading+128)&255)-128;sprite(152+d*8,44,2,2,MOON_TILE,0);}
    if(track_id==2){int d=((SUN_ANGLE-heading+128)&255)-128;sprite(144+d*8,48,4,4,SUN_TILE,0);}
}
/* Big sprite letters, centred, drawn before the karts so they stay on top. */
static void big_text(int y,const char *s){
    int n=0;while(s[n])n++;
    int x=160-n*8;
    for(;*s;s++,x+=16){
        if(*s==' ')continue;
        int i=0;while(big_chars[i]&&big_chars[i]!=*s)i++;
        sprite(x,y,2,2,BIG_FONT+i*4,0);
    }
}
static void messages(void){
    if(paused||state==4)return;
    if(countdown){
        if(countdown>180)big_text(80,"GET READY");
        else{char n[2]={'0'+(countdown+59)/60,0};big_text(80,n);}
    }else if(spin)big_text(60,"SPIN OUT!");
    else if(wrong_way&&ticks%60<40)big_text(60,"WRONG WAY!");
    else if(race_time<45)big_text(60,"GO!");
    else if(lap_notice)big_text(60,lap==3?"FINAL LAP":"LAP 2");
}
/* The HUD panels are repainted only when their layout changes; numbers, standings,
   gauge and wheel update every frame. */
u16 hud_layout;
static void hud(void){
    text_attr=0x8000;
    u16 layout=1+paused+(state==4)*2+new_best*4+(best_time[track_id]?8:0)+(track_id<<4)+(place<<6);
    if(layout!=hud_layout||state==4){
        hud_layout=layout;
        fill(0,0,40,5,2|0x8000);fill(0,24,40,4,2|0x8000);
        for(int r=0;r<4;r++)for(int c=0;c<8;c++)screen[(r<<6)+31+c]=(preview_race[track_id]+r*8+c)|0x8000;
        text(1,0,tracks[track_id].name);
        text(1,4,"TIME");
        if(paused||state==4){
            text(18,0,paused?"PAUSED":"RESULTS");
            text(17,1,paused?"START RESUME":"START RETRY");
            text(17,2,"C     NEXT");text(17,3,"B     TRACKS");
            if(state==4){text(17,4,"FINISH");digit(24,4,place);text(25,4,place==1?"ST":place==2?"ND":place==3?"RD":"TH");}
        }else if(best_time[track_id]){
            text(17,4,"BEST");timer(22,4,best_time[track_id]);
        }
        text(1,25,"LAP");text(6,25,"/3");text(1,27,"POS");
        text(26,25,"SPEED");text(36,25,"MPH");
        if(state==4)center(24,new_best?"NEW BEST TIME":"RACE COMPLETE");
    }
    timer(6,4,race_time);
    /* Leaderboard: each place followed by its driver's face, as on the NES. */
    int order[4]={0,1,2,3};
    for(int i=0;i<4;i++)for(int j=i+1;j<4;j++)if(racers[order[j]].progress>racers[order[i]].progress){int k=order[i];order[i]=order[j];order[j]=k;}
    for(int i=0;i<4;i++){digit(1+i*4,2,i+1);screen[2*64+2+i*4]=(ICON_BASE+racers[order[i]].driver)|0x8000;}
    for(int i=0;i<4;i++){
        sprite(248+(racers[i].x>>7)-4,(racers[i].y>>7)-4,1,1,i?dot_colour[racers[i].driver]:8,0);
        sprites[(sprite_count-1)*4+2]|=0x8000;
    }
    digit(5,25,lap);
    digit(5,27,place);text(6,27,place==1?"ST":place==2?"ND":place==3?"RD":"TH");
    u16 mph=absn(speed)*8;
    digit(33,25,divu(mph,100));digit(34,25,divu(mph,10)%10);digit(35,25,modu(mph,10));
    u16 lit=divu(mulu(mph,12)+8,112);
    u16 *g=&screen[27*64+26];
    for(u16 k=0;k<12;k++)g[k]=(GAUGE_BASE+(k>=lit?0:k<7?1:k<10?2:3))|0x8000;
    int pose=spin?1+((spin>>3)&1):steering&LEFT?1:steering&RIGHT?2:0;
    const u16 *w=&wheel[pose*24];
    for(int r=0;r<3;r++)for(int c=0;c<8;c++)
        screen[(25+r)*64+16+c]=*w++|0x8000;
    text_attr=0;
}
static void navigate(u16 pressed){
    if(state<3){
        if(pressed&(LEFT|RIGHT)){
            if(state==1)driver=(driver+((pressed&LEFT)?3:1))%4;
            if(state==2)track_id=(track_id+((pressed&LEFT)?TRACKS-1:1))%TRACKS;
            effect(250,6);
        }
        if(pressed&B){if(state)state--;}
        else if(pressed&(A|START)){if(state<2)state++;else start_race();}
    }else if(paused||state==4){
        if(pressed&START){if(paused)paused=0;else start_race();}
        else if(pressed&C){track_id=(track_id+1)%TRACKS;start_race();}
        else if(pressed&B){state=2;paused=0;sfx_timer=0;}
    }else if(pressed&START)paused=1;
}

static void hscroll(void){
    /* Per-cell H-scroll: one word per 8-line row for plane B, 32 bytes apart. */
    s16 row[28];
    if(state>=3){
        s16 sky=-heading*8;
        for(int r=0;r<28;r++)row[r]=sky;
        for(int r=5;r<8;r++)row[r]=sky-(cloud_drift>>(8-r));
    }else{
        s16 v=state?menu_scroll>>1:(frame_count>>2)&511;
        for(int r=0;r<28;r++)row[r]=v;
    }
    CTRL=0x8f20;
    REG32(0xc00004)=vram(HSCROLL+2);
    for(int r=0;r<28;r++)DATA=row[r]&0x3ff;
    CTRL=0x8f02;
    REG32(0xc00004)=0x40000010UL;DATA=0;DATA=0;
}
void game_main(void){
    hz=REG8(0xa10001)&0x40?50:60;
    init_video();u32 last=frame_count;
    for(;;){
        u32 now=frame_count;int elapsed=clamp(now-last,1,30);last=now;
        u16 pressed=take_buttons();
        u16 was_paused=paused,old_state=state;
        navigate(pressed);
        if(state!=old_state&&state<3)song_request=4+state;
        if(was_paused||state!=old_state)elapsed=1;
        if(state==3&&!paused){
            for(int i=0;i<elapsed&&state==3;i++){ticks++;race_tick();}
        }
        if(!paused)cloud_drift+=elapsed;
        menu_scroll+=elapsed;
        u16 want=state==0?1:state<3?2:3;
        if(want!=bank||(want==3&&scenery!=track_id+1))load_bank(want);
        sprite_count=0;
        if(state<3){menu();hud_layout=0;}else{messages();celestial();draw_world();draw_karts();hud();}
        finish_sprites();
        palette();
        u16 mode=state==0?0:state<3?1:2+track_id;
        presenting=1;
        now=frame_count;while(frame_count==now){}
        vdp_lock();
        dma(screen,PLANE,64*28);dma(sprites,SAT,sprite_count?sprite_count*4:4);
        for(int k=0;k<3;k++)if(big_upload[k]){
            u16 key=big_upload[k]-1;
            dma(big_art[key/5][key%5],BIG_VRAM+k*24*32,24*16);
            big_shown[k]=big_upload[k];big_upload[k]=0;
        }
        hscroll();
        transfer(colours,0xc0000000UL,64);
        if(mode!=raster_mode){raster_mode=mode;CTRL=mode?0x8014:0x8004;}
        CTRL=0x8174;
        vdp_unlock();
        audio_frame();presenting=0;rendered++;
    }
}
