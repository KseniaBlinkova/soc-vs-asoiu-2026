from pathlib import Path
import random, subprocess, shutil
root=Path(__file__).resolve().parents[1]; out=root/'build/isa_sim'
out.mkdir(parents=True, exist_ok=True)
# An independent ISA interpreter; instructions below are encoded directly,
# without using the project's assembler.
def R(op,a,b,c=0): return op<<19|a<<16|b<<13|c<<10
def I(a,v): return 9<<19|a<<16|(v&65535)
def M(op,a,b,off): return op<<19|a<<16|b<<13|(off&8191)
def B(a,b,t): return 12<<19|a<<16|b<<13|t
def J(t): return 13<<19|t

def reference(words):
 regs=[0]*8; ram=[0]*1024; pc=0; led=result=score=frame=0; rows=[0]*8; pixels=0; race_score=0
 def read(addr):
  if addr<1024: return ram[addr]
  if addr==0xf000:return 5
  if addr==0xf001:return led
  if addr==0xf002:return result
  if addr==0xf003:return 0xbeef
  if 0xf010<=addr<=0xf017:return rows[addr-0xf010]
  if addr==0xf018:return frame
  if addr==0xf019:return score
  raise ValueError('address')
 for step in range(20000):
  if pc>=1024:return regs,ram,1,pc,led,result,pixels,race_score,frame
  w=words[pc] if pc<len(words) else 31<<19
  op=w>>19; a=w>>16&7; b=w>>13&7; c=w>>10&7; target=w&8191; next_pc=(pc+1)&8191; value=None
  if op==0:pass
  elif op==1:value=regs[b]+regs[c]
  elif op==2:value=regs[b]-regs[c]
  elif op==3:value=regs[b]&regs[c]
  elif op==4:value=regs[b]|regs[c]
  elif op==5:value=regs[b]^regs[c]
  elif op==6:value=~regs[b]
  elif op==7:value=regs[b]<<(regs[c]&15)
  elif op==8:value=regs[b]>>(regs[c]&15)
  elif op==9:value=w&65535
  elif op==16:value=((regs[b]<<1)|(regs[b]>>7&1))&255
  elif op in (10,11):
   off=target if target<4096 else target-8192
   addr=(regs[b]+off)&65535
   try:
    if op==10:value=read(addr)
    elif addr<1024:ram[addr]=regs[a]
    elif addr==0xf001:led=regs[a]&1
    elif addr==0xf002:result=regs[a]
    elif 0xf010<=addr<=0xf017:rows[addr-0xf010]=regs[a]&255
    elif addr==0xf018:
     frame=regs[a]&1; race_score=score; pixels=sum(x<<(8*i) for i,x in enumerate(rows))
    elif addr==0xf019:score=regs[a]
    else:raise ValueError('address')
   except ValueError:return regs,ram,1,pc,led,result,pixels,race_score,frame
  elif op==12:
   if regs[a]==regs[b]:next_pc=target
  elif op==13:next_pc=target
  elif op==30:return regs,ram,0,pc,led,result,pixels,race_score,frame
  else:return regs,ram,1,pc,led,result,pixels,race_score,frame
  if value is not None and a:regs[a]=value&65535
  pc=next_pc
 raise AssertionError('reference timeout')

ports='''.clk(clk), .reset(reset), .buttons(3'd5), .random_seed(16'hbeef),
.halted(), .fault(), .reaction_led(), .reaction_result(), .matrix_pixels(), .frame_ready(), .race_over(), .race_score()'''
tb='''`timescale 1ns/1ps
module audit_tb;
reg clk=0; reg reset=1; integer i; integer cycles=0; reg [2047:0] filename;
always #5 clk=~clk;
'''
for mode in (0,1):tb+=f'soc_top #(.PIPELINED({mode}), .PROGRAM_FILE(""), .DATA_FILE("")) d{mode} ({ports});\n'
tb+='''initial begin
if (!$value$plusargs("image=%s",filename)) $fatal;
#1;
$readmemb(filename,d0.memory.rom); $readmemb(filename,d1.memory.rom);
repeat(2) @(negedge clk); reset=0;
while (!(d0.halted && d1.halted) && cycles<20000) begin @(negedge clk); cycles=cycles+1; end
if (cycles==20000) $fatal(1,"timeout");
'''
for mode in (0,1):
 tb+=f'$display("STATE {mode} %d %d %d %d %h %d %d",d{mode}.fault,d{mode}.cpu.execution_address,d{mode}.reaction_led,d{mode}.reaction_result,d{mode}.matrix_pixels,d{mode}.race_score,d{mode}.race_over);\n'
 tb+=f'for(i=1;i<8;i=i+1) $display("REG {mode} %d %d",i,d{mode}.cpu.rf.registers[i]);\n'
 tb+=f'for(i=0;i<1024;i=i+1) $display("RAM {mode} %d %d",i,d{mode}.memory.ram[i]);\n'
tb+='$finish; end\nendmodule\n'
(out/'audit_tb.v').write_text(tb)
subprocess.run([shutil.which('iverilog') or 'iverilog','-g2005','-Wall','-I','rtl','-s','audit_tb','-o',str(out/'audit.vvp'),*[str(p) for p in sorted((root/'rtl').glob('*.v'))],str(out/'audit_tb.v')],check=True)
for seed in range(160):
 rng=random.Random(seed); words=[]
 for idx in range(180):
  choice=rng.randrange(16); a=rng.randrange(8); b=rng.randrange(8); c=rng.randrange(8)
  if choice<9:words.append(R(choice,a,b,c))
  elif choice==9:words.append(I(a,rng.randrange(65536)))
  elif choice==10:words.append(R(16,a,b))
  elif choice==11:words.append(B(a,b,min(180,idx+rng.randrange(1,5))))
  elif choice==12:words.append(J(min(180,idx+rng.randrange(1,5))))
  elif choice==13:words.append(M(rng.choice([10,11]),a,0,rng.randrange(64)))
  else:words.append(I(a,rng.choice([0,1,0xffff,0x8000,0x00ff,0xf000])))
 # Dependency and cache-hit loop, negative offsets, and address wraparound.
 words += [I(7,12),I(6,1)]
 loop=len(words)
 words += [R(2,7,7,6),B(7,0,loop+4),J(loop),M(11,6,0,70)]
 words += [I(2,0xffff),M(11,6,2,1),M(10,3,0,0),I(2,40),M(11,3,2,-9),M(10,4,2,-9)]
 # Exercise MMIO reads/writes and atomic display publication.
 words += [I(1,0xf000),M(10,2,1,0),M(10,3,1,3)]
 for offset in [1,2,*range(16,24),25,24]:words += [M(11,3,1,offset),M(10,4,1,offset)]
 fault=seed%8
 if fault==0: words += [31<<19]
 elif fault==1: words += [M(11,3,1,0)]
 elif fault==2: words += [M(10,3,0,1024)]
 elif fault==3: words += [J(1024)]
 elif fault==4: words += [M(11,3,1,3)]
 elif fault==5: words += [J(1000)]
 elif fault==6: words += [M(11,3,1,0x20)]
 else: words += [30<<19]
 # These stores must never execute past HALT or any fault.
 words += [M(11,6,0,70),M(11,6,1,2)]
 expected=reference(words)
 image=out/'image.bin'; image.write_text('\n'.join(f'{w:024b}' for w in words)+'\n')
 result=subprocess.run([shutil.which('vvp') or 'vvp',str(out/'audit.vvp'),f'+image={image}'],check=True,capture_output=True,text=True)
 for mode in (0,1):
  regs=[0]*8;ram=[0]*1024; state=None
  for line in result.stdout.splitlines():
   p=line.split()
   if len(p)>1 and p[0] in ('STATE','REG','RAM') and int(p[1])==mode:
    if p[0]=='STATE':state=[int(x,16 if i==4 else 10) for i,x in enumerate(p[2:])]
    elif p[0]=='REG':regs[int(p[2])]=int(p[3])
    else:ram[int(p[2])]=int(p[3])
  actual=(regs,ram,*state)
  if actual!=expected:
   (out/'failed.bin').write_text(image.read_text())
   print('FAIL seed',seed,'mode',mode)
   for i,(a,e) in enumerate(zip(actual,expected)):
    if a!=e:print('field',i,'actual',a,'expected',e)
   raise SystemExit(1)
print('PASS: 160 generated programs × 2 CPU modes match independent ISA interpreter')
print('Covered all 16 opcodes, R0, ALU dependencies, branches, cache loops, signed addresses, MMIO, atomic frames, HALT and seven fault paths.')
