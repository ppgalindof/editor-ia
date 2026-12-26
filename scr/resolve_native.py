"""Native Resolve timeline and Fusion assembly. Invoked inside Resolve MCP."""
import json
from pathlib import Path
import math


COMPOSITION_REVISION='r4'
PORTRAIT_COMPOSITION_REVISION='r4'


def save(path,data):
    path=Path(path); temp=path.with_suffix('.working.json')
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8'); temp.replace(path)


def check(value,message):
    if not value: raise RuntimeError(message)
    return value


def node(comp,kind,**inputs):
    tool=check(comp.AddTool(kind),f'Fusion não criou {kind}.')
    for name,value in inputs.items(): tool.SetInput(name,value)
    return tool


def animate(comp,tool,key,values):
    setattr(tool,key,comp.BezierSpline())
    port=getattr(tool,key)
    for frame,value in sorted(dict(values).items()): port[frame]=value


def opacity(comp,merge,start,end,limit,fade_in=7,fade_out=7):
    fade_in=min(fade_in,max(0,(end-start-1)//2)); fade_out=min(fade_out,max(0,(end-start-1)//2))
    # Connecting a BezierSpline to Blend creates an implicit frame-zero key
    # with value 1. Always overwrite that key, even for a late graphic.
    keys=[(0,0),(start,0),(start+fade_in,1),(max(start,end-fade_out-1),1),(end,0)]
    if start>0: keys.insert(0,(start-1,0))
    if end<limit-1: keys.append((limit-1,0))
    animate(comp,merge,'Blend',keys)
    outside=[]
    if start>0: outside.extend((0,start//2,start-1))
    if end<limit: outside.extend((end,(end+limit-1)//2,limit-1))
    for frame in set(outside):
        check(abs(float(merge.GetInput('Blend',frame)))<1e-5,
              f'Fusion deixou {merge.Name} visível fora do intervalo {start}–{end}, no frame {frame}.')


def merge(comp,background,foreground,**inputs):
    tool=node(comp,'Merge',**inputs); tool.Background=background; tool.Foreground=foreground
    return tool


def solid(comp,width,height,rgb,alpha=1):
    return node(comp,'Background',UseFrameFormatSettings=0,Width=width,Height=height,
                TopLeftRed=rgb[0],TopLeftGreen=rgb[1],TopLeftBlue=rgb[2],TopLeftAlpha=alpha)


def mask_rectangle(comp,center,width,height,soft=0):
    return node(comp,'RectangleMask',Center={1:center[0],2:center[1]},Width=width,Height=height,SoftEdge=soft)


def text_node(comp,width,height,line,x,y,size,color,italic=False,reference=False,centered=False):
    return node(comp,'TextPlus',UseFrameFormatSettings=0,Width=width,Height=height,
                StyledText=line,Font='Georgia' if not reference else 'Bahnschrift',
                Style='Italic' if italic else 'Regular',Size=size/1080,
                Center={1:x,2:y},HorizontalLeftCenterRight=0 if centered else -1,VerticalTopCenterBottom=0,
                Red1=color[0],Green1=color[1],Blue1=color[2],Alpha1=1)


def card(comp,base,entry,width,height,origin,limit,text_right=1.0):
    start=max(0,entry['start']-origin); end=min(limit,entry['end']-origin)
    if end<=start: return base
    style=entry['style']; edit=entry.get('edit'); size=edit['size'] if edit else entry['size']
    portrait=width<height
    font_size=round(size*1.45) if portrait else size
    # Text+ renders a narrower glyph in the portrait composition than the
    # landscape sizing estimate. Fit the actual portrait column at that scale.
    glyph_width=.24 if portrait else .58
    line_step=min(62,font_size*.55) if portrait else size*1.22
    x,y={'imagem':(110,330),'rodape':(112,855),'destaque':(205,480),'verso':(135,445)}[style]
    space=(650 if style=='imagem' else 1450)*min(1,(width/height)/(16/9))
    if edit:
        # The editor supplies the center of the text column, rather than its
        # left edge. Fit that column within the occupied panel and safe area.
        ref_width=1080*width/height
        left,right=.04,max(.12,text_right-.04)
        max_space=(right-left)*ref_width
        space=min(space,max_space)
        longest=max((len(row['text'].lstrip('*')) for row in entry['rows']),default=1)
        half=min(space,max(longest*font_size*glyph_width,len(entry['label'])*38*.58))/(2*ref_width)
        center=min(right-half,max(left+half,edit['x']))
        x,y=center*1920,edit['y']*1080
    if portrait:
        y=min(y,864-(len(entry['rows'])-1)*line_step)
    rise,fall=(edit['fade_in'],edit['fade_out']) if edit else (7,7)
    dark=(.055,.05,.045); ivory=(.95,.90,.82); gold=(.85,.67,.39)
    if style!='imagem':
        alpha=edit['shade'] if edit else (.84 if style=='rodape' else .66)
        opaque=alpha==1
        long_label=not opaque and not portrait and style=='destaque' and entry['label'] and end-start>=600
        shade=solid(comp,width,height,dark,max(.82,alpha) if long_label else alpha)
        if style=='rodape' and not opaque: shade.EffectMask=mask_rectangle(comp,(.5,.2),1.1,.4,.025)
        if long_label:
            longest=max((len(row['text'].lstrip('*')) for row in entry['rows']),default=0)
            span=max(min(space,longest*font_size*glyph_width),len(entry['label'])*38*.58)
            left=x-(span/2 if edit else 0)-70
            top=y-158
            panel_height=215+max(0,len(entry['rows'])-1)*line_step
            shade.EffectMask=mask_rectangle(comp,((left+(span+140)/2)/1920,1-(top+panel_height/2)/1080),
                                            (span+140)/1920,panel_height/1080,.02)
        layer=merge(comp,base,shade)
        shade_rise,shade_fall=(0,0) if opaque else (rise,fall)
        opacity(comp,layer,start,end,limit,shade_rise,shade_fall); base=layer
    if entry['label']:
        label=text_node(comp,width,height,entry['label'],x/1920,1-(y-125)/1080,38,gold,reference=True,centered=bool(edit))
        layer=merge(comp,base,label); opacity(comp,layer,start,end,limit,rise,fall); base=layer
    line=solid(comp,width,height,gold)
    line.EffectMask=mask_rectangle(comp,((x if edit else x+72)/1920,1-(y-68)/1080),145/1920,4/1080)
    layer=merge(comp,base,line); opacity(comp,layer,start,end,limit,rise,fall); base=layer
    for index,row in enumerate(entry['rows']):
        at=max(start,row['frame']-origin)
        if at>=end: continue
        highlight=row['text'].startswith('*')
        line_text=row['text'].lstrip('*')
        if not edit: space=min(space,max(1,1824-x))
        fit=min(font_size,max(18,round(space/max(1,len(line_text))/glyph_width)))
        word=text_node(comp,width,height,line_text,x/1920,1-(y+index*line_step)/1080,fit,gold if highlight else ivory,highlight,centered=bool(edit))
        layer=merge(comp,base,word); opacity(comp,layer,at,end,limit,rise,fall); base=layer
    return base


def plate(comp,base,entry,width,height,limit):
    start,end=entry['start'],entry['end']; length=end-start
    illustrated=bool(entry['cards']); edit=entry.get('edit')
    art_width=round(width*(edit['width_fraction'] if edit else (.61 if illustrated else 1)))
    loader=node(comp,'Loader'); loader.Clip=str(entry['path'])
    loader.GlobalIn=0; loader.GlobalOut=limit-1; loader.HoldLastFrame=limit-1
    scale=max(art_width/entry['width'],height/entry['height'])
    resized_width=math.ceil(entry['width']*scale); resized_height=math.ceil(entry['height']*scale)
    resize=node(comp,'BetterResize',Width=resized_width,Height=resized_height,KeepAspect=0); resize.Input=loader
    focus_x,focus_y=(edit['focus_x'],edit['focus_y']) if edit else (.5,.33 if illustrated else .5)
    crop=node(comp,'Crop',XSize=art_width,YSize=height,KeepCentered=0,
              XOffset=round((resized_width-art_width)*focus_x),YOffset=round((resized_height-height)*(1-focus_y)))
    crop.Input=resize
    motion=node(comp,'Transform',Edges=1); motion.Input=crop
    low,high=(edit['zoom_start'],edit['zoom_end']) if edit else ((1.055,1) if entry.get('reverse') else (1,1.055))
    animate(comp,motion,'Size',[(start,low),(end-1,high)])
    panel=solid(comp,width,height,(.062,.059,.059))
    image_layer=merge(comp,panel,motion,Center={1:1-art_width/width/2,2:.5})
    if illustrated and art_width<width:
        fraction=art_width/width
        image_layer.EffectMask=mask_rectangle(comp,(1-fraction/2,.5),fraction+.10,1.25,.08)
    for entry_card in entry['cards']:
        image_layer=card(comp,image_layer,entry_card,width,height,0,limit,text_right=1-art_width/width)
    rise,fall=(edit['fade_in'],edit['fade_out']) if edit else (14,14)
    result=merge(comp,base,image_layer); opacity(comp,result,start,end,limit,rise,fall)
    return result


def decorate(resolve,item,cut,width,height,final=0):
    edit=cut.get('edit')
    if not cut['cards'] and not cut['plates'] and not final and not cut.get('vertical') and not (edit and edit['camera_zoom']>1): return
    resolve.OpenPage('fusion')
    comp=check(item.AddFusionComp(),'Não foi possível criar a composição Fusion.')
    comp.Lock()
    try:
        tools=comp.GetToolList(False)
        base=next(t for t in tools.values() if t.Name.startswith('MediaIn'))
        output=next(t for t in tools.values() if t.Name.startswith('MediaOut'))
        limit=cut['frames']
        if cut.get('vertical'):
            source_width,source_height=cut['source_size']
            scale=max(width/source_width,height/source_height)
            rw,rh=math.ceil(source_width*scale),math.ceil(source_height*scale)
            resize=node(comp,'BetterResize',Width=rw,Height=rh,KeepAspect=0); resize.Input=base
            focus_x,focus_y=(edit['focus_x'],edit['focus_y']) if edit else (.5,.5)
            crop=node(comp,'Crop',XSize=width,YSize=height,KeepCentered=0,
                      XOffset=round((rw-width)*focus_x),YOffset=round((rh-height)*(1-focus_y)))
            crop.Input=resize; base=crop
        else:
            resize=node(comp,'BetterResize',Width=width,Height=height,KeepAspect=0); resize.Input=base; base=resize
        if edit and edit['camera_zoom']>1:
            zoom=edit['camera_zoom']
            center={1:.5+(.5-edit['focus_x'])*(zoom-1),2:.5+(edit['focus_y']-.5)*(zoom-1)}
            transform=node(comp,'Transform',Edges=1,Size=zoom,Center=center); transform.Input=base; base=transform
        for image in cut['plates']: base=plate(comp,base,image,width,height,limit)
        for entry in cut['cards']: base=card(comp,base,entry,width,height,0,limit)
        if final:
            black=solid(comp,width,height,(0,0,0)); layer=merge(comp,base,black)
            animate(comp,layer,'Blend',[(0,0),(max(0,limit-final),0),(limit-1,1)]); base=layer
    finally: comp.Unlock()
    # Connect the completed graph after unlocking so Resolve invalidates the cached source preview.
    output.Input=base
    resolve.OpenPage('edit')
    item.LoadFusionCompByName(item.GetFusionCompNameList()[-1])
    output.Input=base


def prepare_project(resolve,data):
    """Create the owned timeline and insert its pre-aligned source and audio."""
    pm=resolve.GetProjectManager()
    project=pm.GetCurrentProject()
    if project and project.IsRenderingInProgress(): raise RuntimeError('O Resolve já está renderizando outro projeto.')
    # A fresh named project prevents editing unrelated timelines, even on retry.
    project=pm.CreateProject(data['project'])
    if not project and not resolve.GetCurrentPage():
        owned=[name for name in pm.GetProjectListInCurrentFolder() if name.startswith('Tomoteros-')]
        if owned and pm.LoadProject(owned[-1]):
            project=pm.CreateProject(data['project'])
    project=check(project,f'Projeto {data["project"]} já existe ou não pôde ser criado. Preserve-o e use uma nova tentativa.')
    settings={'timelineFrameRate':data['rate'],'timelinePlaybackFrameRate':data['rate'],
              'timelineResolutionWidth':str(data['width']),'timelineResolutionHeight':str(data['height']),
              'colorScienceMode':'davinciYRGB','colorSpaceTimeline':'Rec.709 (Scene)','colorSpaceOutput':'Rec.709 (Scene)'}
    check(project.SetSettings(settings),'Não foi possível configurar o projeto Resolve.')
    pool=project.GetMediaPool()
    source=check(pool.ImportMedia([data['source']]),'Resolve não importou a gravação.')[0]
    timeline=check(pool.CreateEmptyTimeline(data['timeline']),'Não foi possível criar a timeline.')
    check(project.SetCurrentTimeline(timeline),'Não foi possível selecionar a timeline.')
    timeline.SetStartTimecode('01:00:00:00'); offset=timeline.GetStartFrame()
    resolve.OpenPage('edit')
    clips=[]
    for cut in data['cuts']:
        position=offset+cut['timeline_frame']
        appended=check(pool.AppendToTimeline([{'mediaPoolItem':source,'startFrame':cut['in_frame'],'endFrame':cut['out_frame'],'recordFrame':position,'trackIndex':1}]),'Resolve não inseriu um corte.')
        item=appended[0]
        check(round(item.GetStart())==position and round(item.GetDuration())==cut['frames'],'Duração ou posição do corte divergente no Resolve.')
        clips.append(item)
        timeline.AddMarker(cut['timeline_frame'],'Blue',cut['title'],'',1)
    # The original source remains editable on the Edit page and Fusion nodes are per cut.
    audio=timeline.GetItemListInTrack('audio',1)
    check(len(audio)==len(clips),'A gravação não foi montada com o áudio correspondente.')
    voice=data.get('edit',{}).get('voice_lufs',-16)
    check(timeline.NormalizeAudioLevel(audio,{'normalizationMode':'ITU-R BS.1770-4','targetLoudness':voice,'setLevelMode':resolve.NORMALIZE_AUDIO_SET_LEVEL_RELATIVE}), 'Falha na normalização nativa da voz.')
    if data.get('score'):
        music=check(pool.ImportMedia([data['score']]),'Resolve não importou a trilha.')[0]
        check(timeline.AddTrack('audio','stereo'),'Não foi possível criar a faixa de trilha.')
        music_items=check(pool.AppendToTimeline([{'mediaPoolItem':music,'mediaType':2,'startFrame':0,'endFrame':data['total_frames'],'recordFrame':offset,'trackIndex':2}]),'Resolve não inseriu a trilha.')
        if data.get('edit') and not data.get('score_normalized'):
            check(timeline.NormalizeAudioLevel(music_items,{'normalizationMode':'ITU-R BS.1770-4','targetLoudness':data['edit']['music_lufs'],'setLevelMode':resolve.NORMALIZE_AUDIO_SET_LEVEL_RELATIVE}), 'Falha na normalização da trilha.')
    check(pm.SaveProject(),'Não foi possível salvar a montagem inicial.')
    return project,timeline,clips


def decorate_clip(resolve,item,data,index):
    cut=data['cuts'][index]
    if data.get('vertical'):
        item.SetProperties({'ZoomX':1.0,'ZoomY':1.0})
    elif not data.get('edit') and index%2==0 and not cut['cards'] and not cut['plates']:
        item.SetProperties({'ZoomX':1.025,'ZoomY':1.025})
    final=data.get('edit',{}).get('end_fade_frames',30) if index==len(data['cuts'])-1 else 0
    decorate(resolve,item,cut,data['width'],data['height'],final)


def owned_timeline(resolve,data):
    pm=resolve.GetProjectManager(); project=pm.GetCurrentProject()
    if project and project.IsRenderingInProgress(): raise RuntimeError('O Resolve ainda está renderizando.')
    if not project or project.GetName()!=data['project']:
        project=check(pm.LoadProject(data['project']),'Projeto revisado indisponível no Resolve.')
    timeline=check(project.GetCurrentTimeline(),'Timeline revisada indisponível.')
    check(timeline.GetName()==data['timeline'],'Timeline revisada divergente.')
    return project,timeline


def prepare(resolve,manifest_path):
    data=json.loads(Path(manifest_path).read_text(encoding='utf8'))
    state=Path(data['assembly_state'])
    if state.exists():
        owned_timeline(resolve,data)
        return json.loads(state.read_text(encoding='utf8'))
    prepare_project(resolve,data)
    result={'project':data['project'],'cuts':len(data['cuts']),'edited':[]}
    save(state,result)
    return result


def edit_cut(resolve,manifest_path,index):
    data=json.loads(Path(manifest_path).read_text(encoding='utf8'))
    state=Path(data['assembly_state']); progress=json.loads(state.read_text(encoding='utf8'))
    if index in progress['edited']: return {'cut':index,'edited':True}
    _,timeline=owned_timeline(resolve,data)
    clips=sorted(timeline.GetItemListInTrack('video',1),key=lambda item:item.GetStart())
    check(len(clips)==len(data['cuts']),'Número de cortes divergente.')
    item=clips[index]
    check(round(item.GetStart())==timeline.GetStartFrame()+data['cuts'][index]['timeline_frame'], 'Corte divergente.')
    # The API may list inherited compositions even on a fresh cut. Only a
    # composition added after this cut's recorded start belongs to a retry.
    names=item.GetFusionCompNameList() or []
    pending=progress.get('pending')
    if pending and pending['cut']==index:
        for name in set(names)-set(pending['existing']):
            check(item.DeleteFusionCompByName(name),'Não foi possível retomar a composição incompleta.')
    else:
        progress['pending']={'cut':index,'existing':names}; save(state,progress)
    decorate_clip(resolve,item,data,index)
    check(resolve.GetProjectManager().SaveProject(),'Não foi possível salvar a composição.')
    progress['edited'].append(index); progress.pop('pending',None); save(state,progress)
    return {'cut':index,'edited':True}


def render_preview(resolve,manifest_path):
    return render_timeline(resolve,manifest_path)


def render_timeline(resolve,manifest_path):
    data=json.loads(Path(manifest_path).read_text(encoding='utf8'))
    progress=json.loads(Path(data['assembly_state']).read_text(encoding='utf8'))
    check(sorted(progress['edited'])==list(range(len(data['cuts']))),'Montagem editorial ainda incompleta.')
    return render_approved(resolve,manifest_path)


def execute(resolve,manifest_path):
    """Compatibility entry point for recorded pre-0.6 jobs."""
    data=json.loads(Path(manifest_path).read_text(encoding='utf8'))
    receipt=Path(data['receipt'])
    if receipt.exists(): return json.loads(receipt.read_text(encoding='utf8'))
    project,timeline,clips=prepare_project(resolve,data)
    for index,item in enumerate(clips): decorate_clip(resolve,item,data,index)
    return deliver(resolve,project,timeline,data,receipt)


def deliver(resolve,project,timeline,data,receipt):
    resolve.OpenPage('deliver')
    pm=resolve.GetProjectManager()
    check(timeline.GetEndFrame()-timeline.GetStartFrame()==data['total_frames'],'Timeline com duração diferente do plano.')
    check(pm.SaveProject(),'Não foi possível salvar o projeto Resolve.')
    check(timeline.Export(data['drt'],resolve.EXPORT_DRT,resolve.EXPORT_NONE),'Não foi possível exportar a timeline DRT.')
    check(pm.ExportProject(project.GetName(),data['drp']),'Não foi possível exportar o projeto DRP.')
    codec='H264_NVIDIA' if 'H264_NVIDIA' in project.GetRenderCodecs('mp4').values() else 'H264'
    check(project.SetCurrentRenderFormatAndCodec('mp4',codec),'Codec MP4 H.264 indisponível no Resolve.')
    check(project.SetRenderSettings({'SelectAllFrames':True,'TargetDir':data['output_dir'],'CustomName':data['output_name'],
                                     'ExportVideo':True,'ExportAudio':True,'FormatWidth':data.get('render_width',data['width']),'FormatHeight':data.get('render_height',data['height']),
                                     'FrameRate':float(data['rate']),'PixelAspectRatio':'square',
                                     'AudioCodec':'aac','AudioSampleRate':48000,'EncodingProfile':'High','NetworkOptimization':True,
                                     'ColorSpaceTag':'Rec.709','GammaTag':'Rec.709','UseUniqueFilenames':False}), 'Configuração de exportação Resolve rejeitada.')
    render_id=check(project.AddRenderJob(),'Não foi possível criar o job de render.')
    check(project.StartRendering([render_id],False),'Resolve não iniciou a renderização.')
    result={'project':project.GetName(),'timeline':timeline.GetName(),'render_id':render_id,'output':data['output']}
    save(receipt,result)
    return result


def render_approved(resolve,manifest_path):
    """Export the saved native timeline, reusing the render receipt when present."""
    data=json.loads(Path(manifest_path).read_text(encoding='utf8'))
    receipt=Path(data['receipt'])
    if receipt.exists(): return json.loads(receipt.read_text(encoding='utf8'))
    project,timeline=owned_timeline(resolve,data)
    return deliver(resolve,project,timeline,data,receipt)
