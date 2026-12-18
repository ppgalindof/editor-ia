from pathlib import Path
import json
import xml.etree.ElementTree as ET

folder=Path('midia/corporate-prayer')
data=json.loads((folder/'edit.json').read_text(encoding='utf8'))
cuts=data['cuts']
duration=sum(row['frames'] for row in cuts)
doc=ET.Element('xmeml',version='5')

def add(parent,tag,value=None,**attrs):
    node=ET.SubElement(parent,tag,attrs)
    if value is not None:
        node.text=str(value)
    return node

def rate(parent):
    clocks=add(parent,'rate')
    add(clocks,'timebase',30)
    add(clocks,'ntsc','FALSE')

def audio_format(parent):
    add(parent,'depth',16)
    add(parent,'samplerate',48000)
    add(parent,'channelcount',2)

def video_format(parent):
    rate(parent)
    add(parent,'width',1280)
    add(parent,'height',720)
    add(parent,'anamorphic','FALSE')
    add(parent,'pixelaspectratio','square')
    add(parent,'fielddominance','none')

sequence=add(doc,'sequence',id='sequence-1')
add(sequence,'name','Why the Church Prays Together')
add(sequence,'duration',duration)
rate(sequence)
timecode=add(sequence,'timecode')
rate(timecode)
add(timecode,'string','00:00:00:00')
add(timecode,'frame',0)
add(timecode,'displayformat','NDF')
media=add(sequence,'media')
video=add(media,'video')
video_format(add(add(video,'format'),'samplecharacteristics'))
picture_track=add(video,'track')
audio=add(media,'audio')
add(audio,'numOutputChannels',2)
audio_format(add(add(audio,'format'),'samplecharacteristics'))
voice_tracks=[add(audio,'track') for _ in range(2)]
score_tracks=[add(audio,'track') for _ in range(2)]

def clip(track, clip_id, file_name, file_id, kind, start, length, name, define_file=False, source_channel=1):
    item=add(track,'clipitem',id=clip_id)
    add(item,'name',name)
    add(item,'enabled','TRUE')
    add(item,'duration',length)
    rate(item)
    for tag,value in [('start',start),('end',start+length),('in',0),('out',length)]:
        add(item,tag,value)
    file=add(item,'file',id=file_id)
    if define_file:
        path=(folder/file_name).resolve()
        add(file,'name',path.name)
        add(file,'pathurl',path.as_uri())
        rate(file)
        add(file,'duration',length)
        file_media=add(file,'media')
        if kind=='video':
            video_format(add(add(file_media,'video'),'samplecharacteristics'))
        file_audio=add(file_media,'audio')
        audio_format(add(file_audio,'samplecharacteristics'))
        add(file_audio,'channelcount',2)
    source_track=add(item,'sourcetrack')
    add(source_track,'mediatype',kind)
    add(source_track,'trackindex',source_channel)

for i,row in enumerate(cuts,1):
    start=round(row['timeline_in']*30)
    args=(start,row['frames'],row['title'])
    asset=Path(row['media']).name
    clip(picture_track,f'v-{i}',asset,f'chapter-{i}','video',*args,define_file=True)
    for channel,track in enumerate(voice_tracks,1):
        clip(track,f'a-{channel}-{i}',asset,f'chapter-{i}','audio',*args,source_channel=channel)
for channel,track in enumerate(score_tracks,1):
    clip(track,f'score-{channel}','score.wav','score','audio',0,duration,'Original score',define_file=channel==1,source_channel=channel)

ET.indent(doc)
xml=ET.tostring(doc,encoding='unicode')
(folder/'Why-the-Church-Prays-Together.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+xml, encoding='utf8')
print(f'Timeline with {len(cuts)} chapters, two voice channels and two score channels, {duration} frames.')
