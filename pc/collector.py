"""Standalone prediction-only collector for an external MQTT broker/device.

Use a separate public.sqlite from replay's embedded collector. No label key is
loaded. Device result validation rejects simulation timing misrepresentation.
"""
import argparse
import json
import time
from pathlib import Path
from pc.common import ROOT,sha
from pc.mqtt import Client
from pc.protocol import PREFIX,runtime_uuid
from pc.store import Store,validate_result
from pc.settings import mqtt_settings


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host');p.add_argument('--port',type=int);p.add_argument('--config',type=Path)
    p.add_argument('--run-id',required=True);p.add_argument('--database',type=Path,default=ROOT/'runs/live/public.sqlite')
    a=p.parse_args();runtime_uuid(a.run_id);model_sha=sha(ROOT/'models/V1/model.tflite')
    c=Client('collector-'+a.run_id,**mqtt_settings(a.config,a.host,a.port)).connect();c.subscribe(PREFIX+'/#');store=Store(a.database)
    try:
        while True:
            item=c.get(1)
            if not item:continue
            topic,body=item
            if topic.endswith('/window'):continue
            try:
                obj=json.loads(body)
                if topic.endswith('/result'):
                    validate_result(obj,a.run_id,model_sha);store.result(obj)
                    store.state('run',dict(run_id=a.run_id,execution=obj['execution'],model_sha=model_sha))
                elif topic.endswith('/status'):store.state('status',dict(obj,last_seen_monotonic=time.monotonic()))
                elif topic.endswith('/health') and obj.get('run_id')==a.run_id:store.state('health',obj);store.touch()
                store.event(topic.rsplit('/',1)[-1],obj)
            except (ValueError,KeyError,TypeError):store.event('invalid_message',{'topic':topic})
    except KeyboardInterrupt:pass
    finally:c.close();store.close()


if __name__=='__main__':main()
