"""Read optional ignored TOML credentials; never put passwords in CLI arguments."""
from pathlib import Path
import tomllib
from pc.common import ROOT


def mqtt_settings(config=None,host=None,port=None):
    path=Path(config) if config else ROOT/'configs/local.toml'
    data=tomllib.loads(path.read_text(encoding='utf-8-sig')).get('mqtt',{}) if path.is_file() else {}
    return dict(host=host or data.get('host','127.0.0.1'),port=port or int(data.get('port',1883)),
                username=data.get('username',''),password=data.get('password',''))
