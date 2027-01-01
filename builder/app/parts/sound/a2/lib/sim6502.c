/* SPDX-License-Identifier: GPL-2.0-or-later */
// Small 6502 (documented opcodes, binary mode) with exact cycle counts; logs writes to $4000-$5FFF.  Checked against py65 in tests/test_sim6502.py.
#ifndef __wasm__
#include <string.h>
#else
void *memcpy(void *, const void *, unsigned long);   // web/core.c has its own
#endif
#include <stdint.h>
typedef uint8_t u8; typedef uint16_t u16;
static const u8 CY[256]={7,6,0,0,0,3,5,0,3,2,2,0,0,4,6,0,2,5,0,0,0,4,6,0,2,4,0,0,0,4,7,0,6,6,0,0,3,3,5,0,4,2,2,0,4,4,6,0,2,5,0,0,0,4,6,0,2,4,0,0,0,4,7,0,6,6,0,0,0,3,5,0,3,2,2,0,3,4,6,0,2,5,0,0,0,4,6,0,2,4,0,0,0,4,7,0,6,6,0,0,0,3,5,0,4,2,2,0,5,4,6,0,2,5,0,0,0,4,6,0,2,4,0,0,0,4,7,0,
0,6,0,0,3,3,3,0,2,0,2,0,4,4,4,0,2,6,0,0,4,4,4,0,2,5,2,0,0,5,0,0,2,6,2,0,3,3,3,0,2,2,2,0,4,4,4,0,2,5,0,0,4,4,4,0,2,4,2,0,4,4,4,0,2,6,0,0,3,3,5,0,2,2,2,0,4,4,6,0,2,5,0,0,0,4,6,0,2,4,0,0,0,4,7,0,2,6,0,0,3,3,5,0,2,2,2,0,4,4,6,0,2,5,0,0,0,4,6,0,2,4,0,0,0,4,7,0};
// runs from pc until the program returns to $FFFF; returns cycles, -1 on a bad opcode, -2 after `limit` cycles
u8*bank_mem=0; int bank_reg=-1;                       // 16 KB banks at $8000, changed by a write to bank_reg (0 = off)
void set_banks(u8*b,int reg){ bank_mem=b; bank_reg=reg; }
long run6502(u8*m,int pc0,int a0,int x0,int y0,long limit,uint32_t*log,int cap,int*nlog,int*bad){
 u16 pc=pc0; u8 A=a0,X=x0,Y=y0,S=0xFB,C=0,Z=0,N=0,V=0,I=0,D=0; long cy=0; int nl=0; m[0x1FD]=0xFF; m[0x1FC]=0xFE;
 #define RD(q) m[(u16)(q)]
 #define WR(q,v) do{u16 q_=(q);u8 v_=(v); if(q_>=0x4000&&q_<0x6000&&nl<cap)log[nl++]=(uint32_t)q_<<8|v_; if(q_<0x8000||1)m[q_]=v_; if(q_==bank_reg&&bank_mem)memcpy(m+0x8000,bank_mem+v_*16384,16384);}while(0)
 #define NZ(v) do{u8 z_=(v);Z=z_==0;N=z_>>7;}while(0)
 while(pc!=0xFFFF){ if(cy>limit){*nlog=nl;return -2;} u8 op=RD(pc); u16 p=pc; pc++; int c=CY[op]; if(!c){*bad=p<<8|op;*nlog=nl;return -1;} cy+=c;
  int g=op&3,mode=(op>>2)&7,o=op>>5; u16 ea=0; int cross=0; 
  #define W16(q) (RD(q)|RD((u16)((q)+1))<<8)
  if(g==1){ switch(mode){case 0:{u8 z=RD(pc++)+X;ea=m[z]|m[(u8)(z+1)]<<8;}break;case 1:ea=RD(pc++);break;case 2:ea=pc++;break;case 3:ea=W16(pc);pc+=2;break;case 4:{u8 z=RD(pc++);u16 b=m[z]|m[(u8)(z+1)]<<8;ea=b+Y;cross=(b^ea)>>8;}break;case 5:ea=(u8)(RD(pc++)+X);break;case 6:{u16 b=W16(pc);pc+=2;ea=b+Y;cross=(b^ea)>>8;}break;case 7:{u16 b=W16(pc);pc+=2;ea=b+X;cross=(b^ea)>>8;}break;}
   if(o!=4&&cross)cy++;
   u8 v; switch(o){case 0:A|=RD(ea);NZ(A);break;case 1:A&=RD(ea);NZ(A);break;case 2:A^=RD(ea);NZ(A);break;case 3:{v=RD(ea);int r=A+v+C;V=((A^r)&(v^r))>>7&1;C=r>>8;A=r;NZ(A);}break;case 4:WR(ea,A);break;case 5:A=RD(ea);NZ(A);break;case 6:{v=RD(ea);int r=A-v;C=A>=v;NZ((u8)r);}break;case 7:{v=RD(ea)^255;int r=A+v+C;V=((A^r)&(v^r))>>7&1;C=r>>8;A=r;NZ(A);}break;}
   continue; }
  if(g==2&&mode!=2&&mode!=6&&op!=0xA2){ int st=(o==4||o==5); switch(mode){case 1:ea=RD(pc++);break;case 3:ea=W16(pc);pc+=2;break;case 5:ea=(u8)(RD(pc++)+(st?Y:X));break;case 7:{u16 b=W16(pc);pc+=2;ea=b+(st?Y:X);if(o==5&&((b^ea)>>8))cy++;}break;}
   u8 v=o==4?0:RD(ea),t; switch(o){case 0:C=v>>7;v<<=1;WR(ea,v);NZ(v);break;case 1:t=C;C=v>>7;v=v<<1|t;WR(ea,v);NZ(v);break;case 2:C=v&1;v>>=1;WR(ea,v);NZ(v);break;case 3:t=C;C=v&1;v=v>>1|t<<7;WR(ea,v);NZ(v);break;case 4:WR(ea,X);break;case 5:X=v;NZ(X);break;case 6:v--;WR(ea,v);NZ(v);break;case 7:v++;WR(ea,v);NZ(v);break;} continue; }
  if((op&0x1F)==0x10){ int f=op>>6,w=op>>5&1,b=f==0?N:f==1?V:f==2?C:Z; int8_t d=RD(pc++); if(b==w){u16 n=pc+d;cy+=1+((n^pc)>>8!=0);pc=n;} continue; }
  u8 t;int r; switch(op){
   case 0x20:ea=W16(pc);pc++;m[0x100|S--]=pc>>8;m[0x100|S--]=pc&255;pc=ea;break; case 0x60:t=m[0x100|(u8)(++S)];pc=(t|m[0x100|(u8)(++S)]<<8)+1;break;
   case 0x4C:pc=W16(pc);break; case 0x6C:ea=W16(pc);pc=RD(ea)|RD((ea&0xFF00)|((ea+1)&255))<<8;break;
   case 0x48:m[0x100|S--]=A;break; case 0x68:A=m[0x100|(u8)(++S)];NZ(A);break; case 0x08:m[0x100|S--]=N<<7|V<<6|0x30|D<<3|I<<2|Z<<1|C;break; case 0x28:t=m[0x100|(u8)(++S)];N=t>>7;V=t>>6&1;D=t>>3&1;I=t>>2&1;Z=t>>1&1;C=t&1;break;
   case 0x18:C=0;break; case 0x38:C=1;break; case 0x58:I=0;break; case 0x78:I=1;break; case 0xB8:V=0;break; case 0xD8:D=0;break; case 0xF8:D=1;break; case 0xEA:break;
   case 0x0A:C=A>>7;A<<=1;NZ(A);break; case 0x2A:t=C;C=A>>7;A=A<<1|t;NZ(A);break; case 0x4A:C=A&1;A>>=1;NZ(A);break; case 0x6A:t=C;C=A&1;A=A>>1|t<<7;NZ(A);break;
   case 0xAA:X=A;NZ(X);break; case 0x8A:A=X;NZ(A);break; case 0xA8:Y=A;NZ(Y);break; case 0x98:A=Y;NZ(A);break; case 0xBA:X=S;NZ(X);break; case 0x9A:S=X;break; case 0xE8:X++;NZ(X);break; case 0xC8:Y++;NZ(Y);break; case 0xCA:X--;NZ(X);break; case 0x88:Y--;NZ(Y);break;
   case 0xA2:X=RD(pc++);NZ(X);break; case 0xA0:Y=RD(pc++);NZ(Y);break; case 0xA4:Y=RD(RD(pc++));NZ(Y);break; case 0xAC:Y=RD(W16(pc));pc+=2;NZ(Y);break; case 0xB4:Y=RD((u8)(RD(pc++)+X));NZ(Y);break; case 0xBC:{u16 b=W16(pc);pc+=2;ea=b+X;if((b^ea)>>8)cy++;Y=RD(ea);NZ(Y);}break;
   case 0x84:WR(RD(pc++),Y);break; case 0x8C:ea=W16(pc);pc+=2;WR(ea,Y);break; case 0x94:WR((u8)(RD(pc++)+X),Y);break;
   case 0xC0:t=RD(pc++);r=Y-t;C=Y>=t;NZ((u8)r);break; case 0xC4:t=RD(RD(pc++));r=Y-t;C=Y>=t;NZ((u8)r);break; case 0xCC:t=RD(W16(pc));pc+=2;r=Y-t;C=Y>=t;NZ((u8)r);break; case 0xE0:t=RD(pc++);r=X-t;C=X>=t;NZ((u8)r);break; case 0xE4:t=RD(RD(pc++));r=X-t;C=X>=t;NZ((u8)r);break; case 0xEC:t=RD(W16(pc));pc+=2;r=X-t;C=X>=t;NZ((u8)r);break;
   case 0x24:t=RD(RD(pc++));N=t>>7;V=t>>6&1;Z=!(A&t);break; case 0x2C:t=RD(W16(pc));pc+=2;N=t>>7;V=t>>6&1;Z=!(A&t);break;
   default:*bad=p<<8|op;*nlog=nl;return -1; } }
 *nlog=nl; return cy; }
