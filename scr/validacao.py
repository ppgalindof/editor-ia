"""Deterministic QA report and a compact review mosaic."""
from pathlib import Path
import json

from editor import command, preview, validate, probe
from fractions import Fraction
from montagem_canal import parse
from fonte import save_json


def audit(folder, movie, cover, name):
    folder=Path(folder)
    report=folder/'validacao.local.json'
    result={'status':'failed','checks':{},'audio_listening':'not performed by technical QA'}
    try:
        timeline=json.loads((folder/'render'/f'{name}.json').read_text(encoding='utf8'))
        result['video']=validate(movie,timeline)
        pixels=json.loads(command('ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,codec_name','-of','json',cover))['streams'][0]
        result['thumbnail']={'width':pixels['width'],'height':pixels['height'],'bytes':cover.stat().st_size,'codec':pixels['codec_name']}
        result['checks']['thumbnail']=pixels['codec_name']=='mjpeg' and (pixels['width'],pixels['height'])==(1920,1080) and cover.stat().st_size<=2*1024*1024
        if not result['checks']['thumbnail']:
            raise ValueError('Thumbnail fora do perfil esperado.')
        duration=result['video']['duration_seconds']
        candidates=[0.1,max(0,duration-.25)]
        def evenly(items,count):
            if len(items)<=count: return items
            return [items[round(i*(len(items)-1)/(count-1))] for i in range(count)]
        for index,a,b,_ in evenly(timeline.get('illustrations',[]),4):
            cut=timeline['cuts'][index]
            candidates.append(cut['timeline_in']+(a+b)/2-cut['source_in'])
        video,_,source_duration=probe(folder/'source.mp4')
        _,cards,_=parse(folder,source_duration,Fraction(video['avg_frame_rate']))
        card_times=[]
        for index,entries in enumerate(cards):
            cut=timeline['cuts'][index]
            for start,end,_,rows,_,_ in entries:
                at=rows[-1][0]+min(.35,max(0,end-rows[-1][0])/2)
                card_times.append(cut['timeline_in']+at-cut['source_in'])
        candidates.extend(evenly(card_times,5))
        candidates.extend(evenly([cut['timeline_in']+.2 for cut in timeline['cuts']],4))
        candidates.extend(duration*(i+.5)/8 for i in range(8))
        times=[]
        for at in candidates:
            if 0<=at<duration and all(abs(at-other)>.3 for other in times): times.append(at)
            if len(times)==16: break
        times.sort()
        mosaic=folder/'qa-mosaic.working.jpg'
        preview(movie,times,mosaic)
        result.update(status='passed',sample_times=times,mosaic=mosaic.name)
    except (ValueError,OSError,KeyError,IndexError) as exc:
        result['error']=str(exc)
        save_json(report,result)
        raise ValueError(str(exc)) from exc
    save_json(report,result)
    return result
