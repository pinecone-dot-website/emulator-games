/* Wacky Cart: freestanding 68000 game; all VDP transfers occur at vblank. */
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
#define PSG REG8(0xc00011)
#define UP 1
#define DOWN 2
#define LEFT 4
#define RIGHT 8
#define B 16
#define A 64
#define START 128
#define SAT 0xd800
#define PLANE 0xc000
volatile u32 frame_count;
u32 ticks, rendered;
u16 state, driver, track_id, buttons, countdown, place, wrong_way, spin, paused;
s16 speed, heading;
struct Racer { s16 x,y,angle,progress,sector,wp,spin; u16 driver; };
struct Racer racers[4];
u16 screen[64*32], sprites[80*4], depths[40];
u16 sprite_count, old_buttons, sfx_timer, sfx_period;
u16 sky[7*64], sky_shown, sky_upload; /* shown sky + 1; no .data section */
#define MOON_ANGLE 200
/* The closest kart size streams into per-rival slots in the unused window name table. */
#define BIG_VRAM 0xf000
#define BIG_TILE (BIG_VRAM/32)
u16 big_shown[3], big_upload[3]; /* driver*5+view+1 shown/queued per slot; 0 = none */
static const char *const names[]={"DUSTY RHINESTONE","JEFF","KIP","BONNIE BRUISER"};
static const char *const bios[]={"THE RHINESTONE COWBOY","JUST A REGULAR SKELETON","TINY. FAST. ANGRY.","NO BRAKES. NO PROBLEM."};
extern void enable_interrupts(void);
static int absn(int n){return n<0?-n:n;}
static int clamp(int n,int lo,int hi){return n<lo?lo:n>hi?hi:n;}
static u32 vram(u16 a){return 0x40000000UL|((u32)(a&0x3fff)<<16)|(a>>14);}
static void dma(const void *src,u16 addr,u16 words){
    u32 s=(u32)src>>1;
    CTRL=0x9300|(words&255); CTRL=0x9400|(words>>8);
    CTRL=0x9500|(s&255); CTRL=0x9600|((s>>8)&255); CTRL=0x9700|((s>>16)&127);
    volatile u32 command=vram(addr)|0x80;
    REG32(0xc00004)=command;
}
static void palette(void){
    u16 pal[16]={0x0000,0x0e84,0x0666,0x0eee,0x002e,0x0028,0x0aaa,0x0222,0x0444,0x0eca,0x06e6,0x006e,0x0a4e,0x0e84,0x00ee,0x0eee};
    if(track_id==1 && state>=3){pal[1]=0x0420;pal[2]=0x0222;pal[8]=0x0442;pal[9]=0x0624;}
    REG32(0xc00004)=0xc0000000UL;
    for(int p=0;p<4;p++)for(int c=0;c<16;c++){
        u16 v=pal[c];
        /* Driver select: lines 1-2 hold the faces, line 3 the selected driver's colours. */
        if(p)v=state==1&&p<3?face_palettes[p-1][c]:driver_palettes[state<3?driver:(driver+p)%4][c];
        /* Moonlight Mile's twinkling stars: index 4 of lines 1-3, out of phase. */
        if(p&&c==4&&track_id==1&&state>=3){
            static const u16 twinkle[8]={0x0222,0x0444,0x0888,0x0ccc,0x0eee,0x0ccc,0x0888,0x0444};
            v=twinkle[((frame_count>>3)+p*3)&7];
        }
        DATA=v;
    }
}
static void init_video(void){
    static const u16 regs[]={0x8004,0x8114,0x8230,0x833c,0x8407,0x856c,0x8600,0x8700,0x8800,0x8900,0x8aff,0x8b00,0x8c81,0x8d34,0x8e00,0x8f02,0x9001,0x9100,0x9200,0x9300,0x9400,0x9500,0x9600,0x9700};
    (void)CTRL;
    for(int i=0;i<24;i++)CTRL=regs[i];
    REG32(0xc00004)=vram(0);for(int i=0;i<16384;i++)REG32(0xc00000)=0;
    REG32(0xc00004)=0x40000010UL;for(int i=0;i<40;i++)DATA=0;
    REG32(0xc00004)=vram(0);
    for(int i=0;i<TILE_COUNT*8;i++)REG32(0xc00000)=tile_data[i];
    for(int i=0;i<768;i++)REG32(0xc00000)=preview_tiles[i];
    palette();
    PSG=0x9f;PSG=0xbf;PSG=0xdf;PSG=0xff;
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
static void fill(int x,int y,int w,int h,u16 t){for(int j=y;j<y+h;j++)for(int i=x;i<x+w;i++)screen[j*64+i]=t;}
static void text(int x,int y,const char *s){while(*s && x<40){screen[y*64+x++]=16+(*s++-32);}}
static void center(int y,const char *s){int n=0;while(s[n])n++;text((40-n)/2,y,s);}
static void digit(int x,int y,int n){screen[y*64+x]=16+'0'-32+n;}
static void sprite(int x,int y,int cols,int rows,int tile,int pal){
    if(sprite_count>=79||x<=-cols*8||x>=320||y<=-rows*8||y>=224)return;
    int i=sprite_count++*4;
    sprites[i]=y+128;sprites[i+1]=((cols-1)<<10)|((rows-1)<<8)|sprite_count;
    sprites[i+2]=(state<3?0x8000:0)|(pal<<13)|tile;sprites[i+3]=x+128;
}
static void finish_sprites(void){
    if(sprite_count)sprites[(sprite_count-1)*4+1]&=0xff00;
    else for(int i=0;i<4;i++)sprites[i]=0;
}
static void illustration(int x,int y,int who){
    /* Map the selected driver's colour into palette 0 for menu illustrations. */
    for(int c=0;c<8;c++)for(int r=0;r<2;r++)sprite(x+c*8,y+r*24,1,3,portraits[who]+c*6+r*3,1);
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
    int x=x0+(10-n)/2;text(x,16,labels[i]);
    if(on)for(int k=0;k<n;k++)screen[16*64+x+k]|=3<<13;
}
static void preview(int x,int y){for(int r=0;r<4;r++)for(int c=0;c<8;c++)screen[(y+r)*64+x+c]=preview_base[track_id]+r*8+c;}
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
        if(i==0&&delta){wrong_way=delta<0?120:0;if(delta>0&&before>=0&&before/n!=r->progress/n)effect(140,24);}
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
    heading=192;speed=0;spin=0;wrong_way=0;place=4;countdown=240;paused=0;state=3;
    effect(420,15);
}
static void race_tick(void){
    const struct Track *t=&tracks[track_id];struct Racer *p=&racers[0];
    if(paused||state==4)return;
    if(countdown){countdown--;if(countdown%60==0)effect(countdown?420:180,20);return;}
    if(wrong_way)wrong_way--;
    if(spin){spin--;heading=(heading+9)&255;speed=3;}
    else{
        if(buttons&LEFT)heading=(heading-2)&255;
        if(buttons&RIGHT)heading=(heading+2)&255;
        if(buttons&(DOWN|B)){if(speed>-6 && !(ticks&1))speed--;}
        else if(buttons&(UP|A)){if(speed<14 && !(ticks&3))speed++;}
        else if(!(ticks&7)){if(speed>0)speed--;else if(speed<0)speed++;}
    }
    p->angle=heading;
    int dx=((s16)sine[(heading+64)&255]*speed)>>8,dy=((s16)sine[heading]*speed)>>8;
    int radius=36;
    if(!solid(p->x+dx+(dx<0?-radius:radius),p->y))p->x+=dx;
    else if(speed){speed-=speed/4;effect(750,4);}
    if(!solid(p->x,p->y+dy+(dy<0?-radius:radius)))p->y+=dy;
    else if(speed){speed-=speed/4;effect(750,4);}
    for(int k=0;k<2;k++)if(!spin&&absn(p->x-t->oil[k][0])<55&&absn(p->y-t->oil[k][1])<55){spin=90;effect(900,40);}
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
    if(p->progress>=3*t->nsec){state=4;effect(100,90);}
}
static void sound(int elapsed){
    if(state>=3 && !paused){
        int period=800-absn(speed)*35;
        PSG=0xa0|(period&15);PSG=(period>>4)&63;PSG=0xb9;
    }else PSG=0xbf;
    if(sfx_timer){PSG=0x80|(sfx_period&15);PSG=(sfx_period>>4)&63;PSG=0x94;sfx_timer=sfx_timer>elapsed?sfx_timer-elapsed:0;}
    else PSG=0x9f;
    /* Moonlight Mile's Am-F-C-G bass accompaniment, one note per 15 ticks. */
    if(track_id==1&&state==3&&!paused&&!countdown){
        static const u16 notes[]={508,339,254,339,640,427,320,427,856,571,428,571,762,508,381,508};
        int n=notes[(ticks/15)&15];PSG=0xc0|(n&15);PSG=(n>>4)&63;PSG=0xda;
    }else PSG=0xdf;
}
static void menu(void){
    fill(0,0,40,28,7);fill(0,0,40,2,0);fill(0,26,40,2,0);
    for(int x=0;x<40;x++){screen[3*64+x]=CHECK_TILE;screen[24*64+x]=CHECK_TILE;}
    if(state==0){
        center(6,"W A C K Y   C A R T");center(8,"16-BIT GRAND PRIX");
        illustration(128,92,driver);
        center(19,"FOUR DRIVERS. THREE TRACKS.");center(21,"PRESS START");center(26,"A GAS   B BRAKE   D-PAD STEER");
    }else if(state==1){
        center(1,"CHOOSE YOUR DRIVER");for(int i=0;i<4;i++)card(i);
        center(18,names[driver]);center(20,bios[driver]);
        center(22,"LEFT / RIGHT TO CHOOSE");center(26,"A OR START TO CONTINUE");
    }else{
        center(1,"CHOOSE YOUR TRACK");center(6,tracks[track_id].name);center(8,tracks[track_id].desc);
        preview(16,11);center(18,track_id==1?"NIGHT RACE / MUSIC ON":"THREE LAPS / THREE RIVALS");
        center(21,"LEFT / RIGHT TO CHOOSE");center(26,"A STARTS RACE   B GOES BACK");
    }
}
/* 40 eight-pixel rays. Prebuilt edge tiles retain pixel-accurate wall heights. */
static void draw_world(void){
    struct Racer *p=&racers[0];
    for(int col=0;col<40;col++){
        int a=(heading+ray_offsets[col])&255;
        int dx=sine[(a+64)&255],dy=sine[a];
        int cx=p->x>>8,cy=p->y>>8;
        int stepx=dx<0?-1:1,stepy=dy<0?-1:1;
        int ix=reciprocal[absn(dx)],iy=reciprocal[absn(dy)];
        int tx=dx?((s32)(s16)(dx<0?(p->x&255):256-(p->x&255))*(s16)ix)>>8:32767;
        int ty=dy?((s32)(s16)(dy<0?(p->y&255):256-(p->y&255))*(s16)iy)>>8:32767;
        int dist=2048,hit=0,entry=0,cell=0;
        for(int step=0;step<24;step++){
            if(cx<0||cy<0||cx>=32||cy>=16)break;
            int leave=tx<ty?tx:ty;
            cell=tracks[track_id].map[cy*32+cx];
            if(cell && cell<3){dist=entry;hit=1;break;}
            if(cell>=3){
                int kind=(cell-3)>>1;
                int u=p->x-cx*256,v=p->y-cy*256;
                int ex=u+(((s32)(s16)dx*(s16)(entry+1))>>8);
                int ey=v+(((s32)(s16)dy*(s16)(entry+1))>>8);
                int inside=kind==0?ex+ey<256:kind==1?ex+ey>256:kind==2?ex>ey:ex<ey;
                if(inside){dist=entry;hit=1;break;}
                int denom=kind<2?dx+dy:dx-dy;
                int numer=kind<2?256-u-v:v-u;
                if(denom){
                    int t=(numer*256)/denom;
                    if(t>=entry&&t<leave){dist=t;hit=1;break;}
                }
            }
            if(tx<ty){entry=tx;tx+=ix;cx+=stepx;}else{entry=ty;ty+=iy;cy+=stepy;}
            if(entry>=2048)break;
        }
        int depth=clamp(((s32)(s16)dist*(s16)ray_cos[col])>>8,16,2048);depths[col]=depth;
        int h=hit?clamp(22000/depth,2,90):0;
        int top=96-(track_id==2?0:h/4),bottom=96+h;
        int wall=(cell>=3?(cell-3)&1:(cx+cy)&1)?4:3;
        if(depth>650)wall=wall==4?5:6;
        for(int row=5;row<24;row++){
            int y0=row*8,t;
            if(y0+8<=top){
                /* Moonlight Mile's sky is plane B, scrolled with the heading. */
                t=track_id==1?0:1;
                int cloud=(col+(heading>>2))%40;
                if(track_id!=1&&row==7&&cloud>5&&cloud<13)t=CLOUD_TILE;
            }else if(y0>=bottom)t=(row>16&&((row+(ticks>>3))&3)==0)?ROAD_TILE:2;
            else if(y0<top)t=EDGE_BASE+(wall-3)*16+(top-y0);
            else if(y0+8>bottom)t=EDGE_BASE+(wall-3)*16+8+(bottom-y0);
            else t=wall;
            screen[row*64+col]=t;
        }
    }
}
static int project(int x,int y,int *sx,int *depth){
    int dx=x-racers[0].x,dy=y-racers[0].y;
    s16 co=sine[(heading+64)&255],si=sine[heading];
    *depth=((s32)dx*co+(s32)dy*si)>>8;
    if(*depth<48)return 0;
    int across=((s32)dy*co-(s32)dx*si)>>8;
    *sx=160+(across*277)/(*depth);
    return *sx>-48&&*sx<368;
}
static void draw_karts(void){
    /* Nearest first: lower SAT index wins where sprites overlap. */
    int order[3]={1,2,3},ds[4]={0},xs[4]={0};
    for(int i=1;i<4;i++)if(!project(racers[i].x,racers[i].y,&xs[i],&ds[i]))ds[i]=32767;
    for(int i=0;i<3;i++)for(int j=i+1;j<3;j++)if(ds[order[j]]<ds[order[i]]){int k=order[i];order[i]=order[j];order[j]=k;}
    for(int k=0;k<3;k++){
        int i=order[k],depth=ds[i];if(depth==32767)continue;
        int size=clamp((26000/depth)/8-1,0,5);
        int diff=(racers[i].angle-heading+16)&255,view=diff>>5;
        int flip=view>4;if(flip)view=8-view;
        const struct Art *art=size<5?&kart_art[racers[i].driver][view][size]:0;
        struct Art big;
        if(size==5){
            /* Rival i owns slot i-1; queue an upload when it needs a different picture. */
            u16 key=racers[i].driver*5+view+1;
            if(big_shown[i-1]!=key)big_upload[i-1]=key;
            big.tile=BIG_TILE+(i-1)*24;big.width=48;big.rows=4;art=&big;
        }
        int left=xs[i]-art->width/2,y=96+22000/depth-art->rows*8;
        for(int c=0;c<art->width/8;c++){
            int x=left+c*8,ray=clamp((x+4)/8,0,39);
            if(x>=-7&&x<320&&depth<depths[ray]+24){int tile=art->tile+(flip?art->width/8-1-c:c)*art->rows;if(flip)tile|=0x0800;sprite(x,y,1,art->rows,tile,i);}
        }
    }
    for(int i=0;i<2;i++){
        int x,d;if(project(tracks[track_id].oil[i][0],tracks[track_id].oil[i][1],&x,&d)&&d<1500&&d<depths[clamp(x/8,0,39)]){
            int w=clamp(5000/d,1,4);for(int c=0;c<w;c++)sprite(x-w*4+c*8,96+22000/d,1,1,7,0);
        }
    }
}
static void moon(void){
    /* Fixed in the world: 8 pixels per heading unit, matching the sky's scroll. */
    int d=((MOON_ANGLE-heading+128)&255)-128;
    if(track_id==1)sprite(152+d*8,44,2,2,MOON_TILE,0);
}
static void set_sky(void){
    /* Plane B rows 5-11: the night panorama, a plain sky behind the wall tops, or empty. */
    u16 want=state>=3?track_id:3;
    if(want+1==sky_shown)return;
    for(int i=0;i<7*64;i++)sky[i]=want==1?sky_moon[i]:want<3?1:0;
    sky_shown=want+1;sky_upload=1;
}
static void hud(void){
    fill(0,0,40,5,7);preview(31,0);
    int order[4]={0,1,2,3};
    for(int i=0;i<4;i++)for(int j=i+1;j<4;j++)if(racers[order[j]].progress>racers[order[i]].progress){int k=order[i];order[i]=order[j];order[j]=k;}
    text(1,0,"WACKY CART");text(15,0,tracks[track_id].name);
    /* Leaderboard: each place followed by its driver's face, as on the NES. */
    for(int i=0;i<4;i++){digit(1+i*4,2,i+1);screen[2*64+2+i*4]=ICON_BASE+racers[order[i]].driver;}
    for(int i=0;i<4;i++){
        static const u16 dots[]={12,10,11,13};
        sprite(248+(racers[i].x>>7)-4,(racers[i].y>>7)-4,1,1,i?dots[racers[i].driver]:14,0);
        sprites[(sprite_count-1)*4+2]|=0x8000;
    }
    fill(0,24,40,4,7);fill(0,24,40,1,CHECK_TILE);
    text(1,26,"LAP");digit(5,26,clamp(racers[0].progress/tracks[track_id].nsec+1,1,3));text(6,26,"/3");
    text(10,26,"POS");digit(14,26,place);text(26,26,"SPEED");
    int mph=absn(speed)*8;digit(32,26,mph/100);digit(33,26,mph/10%10);digit(34,26,mph%10);
    /* Dashboard wheel, responding to steering. */
    for(int c=0;c<6;c++)screen[26*64+18+c]=c==0||c==5?15:8;
    screen[27*64+19]=15;screen[27*64+22]=15;
    screen[26*64+20+((buttons&LEFT)?-1:(buttons&RIGHT)?1:0)]=14;
    if(countdown){fill(14,12,12,3,0);if(countdown>180)center(13,"GET READY");else digit(19,13,(countdown+59)/60);}
    else if(ticks%60<40&&wrong_way){fill(13,6,14,1,0);center(6,"WRONG WAY!");}
    if(spin){fill(15,7,10,1,0);center(7,"SPIN OUT!");}
    if(paused){fill(12,11,16,5,0);center(12,"PAUSED");center(14,"START TO RESUME");}
    if(state==4){fill(8,10,24,7,0);center(11,"FINISH!");text(14,13,"PLACE");digit(21,13,place);center(15,"START TO RACE AGAIN");}
}
void game_main(void){
    init_video();u32 last=frame_count;
    for(;;){
        u32 now=frame_count;int elapsed=clamp(now-last,1,30);last=now;
        buttons=read_pad();u16 pressed=buttons&~old_buttons;old_buttons=buttons;
        if(state<3){
            if(pressed&(LEFT|RIGHT)){
                if(state==1)driver=(driver+((pressed&LEFT)?3:1))%4;
                if(state==2)track_id=(track_id+((pressed&LEFT)?2:1))%3;
                effect(250,6);
            }
            if(pressed&B){if(state)state--;}
            else if(pressed&(A|START)){if(state<2)state++;else start_race();}
        }else if(pressed&START){if(state==4)state=1;else paused=!paused;}
        if(state>=3)for(int i=0;i<elapsed;i++){ticks++;race_tick();}
        else ticks+=elapsed;
        sprite_count=0;
        if(state<3)menu();else{draw_world();draw_karts();moon();hud();}
        set_sky();
        if(state>=3){
            for(int y=0;y<5;y++)for(int x=0;x<40;x++)screen[y*64+x]|=0x8000;
            for(int y=24;y<28;y++)for(int x=0;x<40;x++)screen[y*64+x]|=0x8000;
        }
        finish_sprites();
        now=frame_count;while(frame_count==now){}
        dma(screen,PLANE,64*28);dma(sprites,SAT,sprite_count?sprite_count*4:4);
        if(sky_upload){dma(sky,0xe000+5*128,7*64);sky_upload=0;}
        for(int k=0;k<3;k++)if(big_upload[k]){
            u16 key=big_upload[k]-1;
            dma(big_art[key/5][key%5],BIG_VRAM+k*24*32,24*16);
            big_shown[k]=big_upload[k];big_upload[k]=0;
        }
        REG32(0xc00004)=vram(0xd002);DATA=state>=3?(u16)(-heading*8)&0x3ff:0;
        palette();
        sound(elapsed);rendered++;
    }
}
