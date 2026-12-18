from english_edit import assets, render, encoder, rate, refs, Path, json

header=Path('edicao/titulos.ass').read_text(encoding='utf8').split('Dialogue:')[0]
def stamp(t):
    ticks=round(t*100)
    return f'0:{ticks//6000:02}:{ticks//100%60:02}.{ticks%100:02}'

def event(a,b,style,settings,line):
    return f'Dialogue: 0,{stamp(a)},{stamp(b)},{style},,0,0,0,,{{{settings}}}{line}\n'

def line(a,b,x,y,size,words,style='Titulo',italic=False):
    tags=rf'\an4\fs{size}\fad(260,180)\move({x},{y+20},{x},{y},0,510)'
    tags+=rf'\clip({x-15},{y-size},{x-14},{y+size})\t(0,510,0.68,\clip({x-15},{y-size},1920,{y+size}))'
    if italic:
        tags+=r'\i1\c&H9CCDF0&'
    return event(a,b,style,tags,words)

def rule(a,b,x,y):
    tags=rf'\an7\pos({x},{y})\bord0\shad0\1c&H79ACD6&\fad(200,230)\fscx1\t(0,760,0.6,\fscx100)\p1'
    return event(a,b,'Titulo',tags,'m 0 0 l 120 0 120 3 0 3')

events=[]
def card(a,b,ref,rows,x=148,y=420,size=77):
    if ref:
        events.append(line(a,b,x,y-99,36,ref,'Ref'))
    events.append(rule(a,b,x,y-53))
    for j,(start,words) in enumerate(rows):
        emphasis=words.startswith('*')
        events.append(line(start,b,x,y+j*round(size*1.11),size,words.lstrip('*'),italic=emphasis))

card(.23,5.35,'JOHN  1:18',[(.57,'Johnathan Brown')],1190,515,70)
card(6.32,9.67,'',[(6.75,'What did'),(7.42,'*he see?')],1220,470,101)
card(11.28,17.05,'EXODUS  33:21',[(13.02,'“Behold, there is a place'),(13.94,'by me where you shall'),(15.12,'*stand on the rock,')],size=73)
card(17.06,21.40,'EXODUS  33:22',[(17.08,'and while my glory'),(17.64,'passes by, I will put you'),(19.46,'*in a cleft of the rock,')],size=72)
card(21.41,24.69,'EXODUS  33:22',[(21.42,'and I will cover you'),(21.98,'with my hand until'),(22.86,'*I have passed by.')],size=74)
card(24.70,28.18,'EXODUS  33:23',[(24.72,'Then I will take away'),(25.51,'my hand, and you'),(26.42,'*shall see my back,')],size=74)
card(28.19,31.36,'EXODUS  33:23',[(28.2,'but my face'),(29.0,'*shall not be seen.”')],y=474,size=89)
card(35.02,39.17,'',[(35.12,'the'),(35.46,'*afterglow')],y=445,size=121)
card(43.68,47.87,'',[(43.73,'A passing'),(44.32,'*glory')],1210,465,98)
card(51.55,55.69,'2 CORINTHIANS  4:6',[(52.04,'the glory of God'),(53.11,'in the face of'),(54.16,'*Jesus Christ')],1190,477,73)
card(55.70,59.55,'COLOSSIANS  1:15',[(55.73,'who is the image'),(56.72,'of the'),(57.51,'*invisible God.')],1190,470,74)
card(60.27,64.38,'',[(60.32,'the love'),(60.97,'*of Jesus')],y=330,size=101)
card(64.44,69.94,'',[(64.55,'the love'),(65.44,'*of the Father')],y=330,size=101)
card(77.13,81.01,'',[(77.32,'visible'),(79.14,'*invisible')],1210,475,99)
card(81.08,85.02,'',[(81.11,'No man has'),(81.86,'seen God'),(83.27,'*until now.')],1200,453,82)
card(92.31,99.22,'JOHN  14:9',[(95.47,'“Whoever has seen me'),(96.53,'*has seen the Father.”')],y=455,size=80)
card(109.38,113.65,'',[(109.68,'images of'),(110.41,'*the image')],1215,483,95)
card(119.10,126.20,'',[(119.46,'communion'),(122.01,'between'),(123.02,'*Father and Son')],x=120,y=439,size=78)
Path('english/motion.ass').write_text(header+''.join(events),encoding='utf8')
cover=event(0,1,'Ref',r'\pos(126,214)\fs48\fsp8','JOHN  1:18')
for text,y,size,color in [('What did',398,149,''),('Moses',588,224,r'\i1\c&H93C9EF&'),('see?',798,187,'')]:
    cover+=event(0,1,'Titulo',rf'\pos(115,{y})\fs{size}'+color,text)
Path('english/cover.ass').write_text(header+cover,encoding='utf8')
render('-i',refs/'moses.png','-vf','scale=1920:1080,ass=english/cover.ass','-frames:v',1,'-q:v',2,'english/thumbnail.jpg')
render('-f','lavfi','-i',f'color=black@0.0:s=1920x1080:r={rate}:d=127.05,format=rgba',
       '-vf','ass=english/motion.ass:alpha=1','-frames:v',3046,'-c:v','qtrle','-pix_fmt','argb',assets/'Scripture.mov')
render('-i',assets/'illustrated.mp4','-i','entrega/Moises.mp4','-map','0:v','-map','1:a',
       '-vf','ass=english/motion.ass',*encoder,'-c:a','copy','-movflags','+faststart','english/What-Did-Moses-See.mp4')
