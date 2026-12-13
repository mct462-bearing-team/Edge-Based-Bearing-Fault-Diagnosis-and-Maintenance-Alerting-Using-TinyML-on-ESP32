"""Interactive local-only Wi-Fi setup; passwords never enter chat/logs/argv."""
import getpass
import ipaddress
import json
import re
import secrets
import socket
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    print('Keep the PC and classic ESP32 on the same private 2.4 GHz Wi-Fi.')
    ssid=input('Wi-Fi SSID: ').strip();password=getpass.getpass('Wi-Fi password (hidden): ')
    candidates=sorted({a[4][0] for a in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET) if ipaddress.ip_address(a[4][0]).is_private and not ipaddress.ip_address(a[4][0]).is_loopback})
    print('Local IPv4 candidates:',', '.join(candidates))
    default=candidates[0] if len(candidates)==1 else ''
    host=input('PC Wi-Fi IPv4'+(' ['+default+']' if default else '')+': ').strip() or default
    if not host or not ipaddress.ip_address(host).is_private or ipaddress.ip_address(host).is_loopback:raise ValueError('A private LAN IPv4, not localhost, is required')
    port=int(input('MQTT port [1883]: ').strip() or '1883')
    if not ssid or len(ssid.encode())>32 or len(password.encode())>64 or not 1<=port<=65535:raise ValueError('Invalid network settings')
    username='mct462';mqtt_password=secrets.token_urlsafe(24)
    config=ROOT/'configs/device_network.local.json'
    config.write_text(json.dumps(dict(ssid=ssid,password=password,host=host,port=port,username=username,mqtt_password=mqtt_password),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    pc_config=ROOT/'configs/local.toml';old=pc_config.read_text(encoding='utf-8-sig') if pc_config.is_file() else ''
    section='[mqtt]\nhost = '+json.dumps(host)+'\nport = '+str(port)+'\nusername = '+json.dumps(username)+'\npassword = '+json.dumps(mqtt_password)+'\n'
    if re.search(r'(?m)^\[mqtt\]\s*$',old):old=re.sub(r'(?ms)^\[mqtt\]\s*\n.*?(?=^\[|\Z)',lambda _:section+'\n',old)
    else:old=old.rstrip()+'\n\n'+section
    pc_config.write_text(old,encoding='utf-8')
    print('Saved ignored local device/PC settings. No password printed. Next:')
    print('.\\.venv\\Scripts\\python.exe tools\\run_device_validation.py --mode clean --configure-device')


if __name__=='__main__':main()
