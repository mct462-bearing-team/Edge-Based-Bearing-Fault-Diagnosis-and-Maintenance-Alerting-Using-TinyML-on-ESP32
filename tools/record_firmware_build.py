"""Record existing ESP-IDF build artifacts; this does not certify flashing."""
import datetime
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pc.common import ROOT, EVIDENCE, read_json, sha, write_json


def record():
    build = ROOT / 'firmware/build'
    description = read_json(build / 'project_description.json')
    app = description['project_name']
    paths = [build / (app + '.bin'), build / (app + '.elf'),
             build / 'bootloader/bootloader.bin', build / 'partition_table/partition-table.bin']
    if not all(p.is_file() for p in paths):
        raise FileNotFoundError('Complete firmware build artifacts are required')
    source = [ROOT / 'firmware/CMakeLists.txt', ROOT / 'firmware/sdkconfig.defaults',
              ROOT / 'firmware/partitions.csv', ROOT / 'firmware/dependencies.lock']
    source += [p for p in (ROOT / 'firmware/main').iterdir() if p.is_file()]
    result = dict(
        execution='esp_idf_build', flashed=False,
        recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        project=app, idf_version=description.get('idf_ver'), target=description.get('target'),
        model_sha256=sha(ROOT / 'models/V1/model.tflite'),
        artifacts=[dict(path=p.relative_to(ROOT).as_posix(), bytes=p.stat().st_size,
                        sha256=sha(p)) for p in paths],
        source_hashes={p.relative_to(ROOT).as_posix(): sha(p) for p in source})
    write_json(EVIDENCE / 'firmware_build.json', result)
    print('Actual build artifact sizes/hashes recorded; flashing is verified separately.')
    return result


if __name__ == '__main__':
    record()
