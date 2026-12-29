# -*- coding: utf-8 -*-
"""تحديث البرنامج نفسه: نسخة أحدث تنزل من رابط ثابت وتشتغل عند إغلاق البرنامج.

كل شي هنا «إذا قدر»: بلا إنترنت، أو رابط ميت، أو مانيفست خرب — البرنامج يفتح
مثل ما هو، والخطأ يصير جملة عربية على الشاشة، مو نصف تنصيب.
"""
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request

from .paths import APP_NAME, EXE_NAME, MANIFEST_URL, app_home, running_exe

CHECK_TIMEOUT = 20
DOWNLOAD_TIMEOUT = 60
CHUNK = 256 * 1024
MAX_BYTES = 400 * 1024 * 1024
USER_AGENT = 'MultaqaPDF-updater'
SHA_RE = re.compile(r'[0-9a-f]{64}\Z')

LAST_ERROR = ''


class UpdateError(Exception):
    """رسالة عربية آمنة للعرض."""


def version_tuple(text):
    parts = []
    for piece in str(text or '').strip().lstrip('vV').split('.'):
        digits = ''.join(char for char in piece if char.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def is_newer(remote, current):
    return version_tuple(remote) > version_tuple(current)


def _context():
    """شهادات النظام نفسها (وندوز/كاسبرسكي)، عبر truststore إذا كانت موجودة."""
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return ssl.create_default_context()


def _get(url, timeout):
    request = Request(url, headers={'User-Agent': USER_AGENT, 'Cache-Control': 'no-cache'})
    return urllib.request.urlopen(request, timeout=timeout, context=_context())


def parse_manifest(raw):
    try:
        data = json.loads(raw)
    except ValueError as error:
        raise UpdateError('ملف التحديث مو مفهوم.') from error
    version = str(data.get('version') or '').strip()
    url = str(data.get('url') or '').strip()
    sha256 = str(data.get('sha256') or '').strip().lower()
    size = int(data.get('size') or 0)
    notes = str(data.get('notes') or '')
    if not version or not url.startswith('https://'):
        raise UpdateError('ملف التحديث ناقص.')
    if not SHA_RE.match(sha256):
        raise UpdateError('بصمة الملف مو صحيحة.')
    return {'version': version, 'url': url, 'sha256': sha256, 'size': size, 'notes': notes}


def fetch(url=None, timeout=CHECK_TIMEOUT):
    address = url or MANIFEST_URL
    try:
        with _get(address, timeout) as response:
            raw = response.read(64 * 1024).decode('utf-8', 'replace')
    except (URLError, OSError, ssl.SSLError) as error:
        raise UpdateError('ما وصلنا لملف التحديث — تأكد من الإنترنت.') from error
    return parse_manifest(raw)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(CHUNK), b''):
            digest.update(block)
    return digest.hexdigest()


def versions_dir():
    folder = app_home() / 'versions'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def safe_name(text):
    return re.sub(r'[^0-9A-Za-z._-]+', '_', str(text))[:40] or 'build'


def staged_exe(version):
    return versions_dir() / safe_name(version) / EXE_NAME


def download(release, target, progress=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix('.part')
    written = 0
    try:
        with _get(release['url'], DOWNLOAD_TIMEOUT) as response, open(temp, 'wb') as handle:
            while True:
                block = response.read(CHUNK)
                if not block:
                    break
                written += len(block)
                if written > MAX_BYTES:
                    raise UpdateError('الملف أكبر من المعقول — وقفنا التنزيل.')
                handle.write(block)
                if progress is not None:
                    progress(written, release.get('size') or 0)
        digest = sha256_file(temp)
        if digest != release['sha256']:
            raise UpdateError('الملف اللي نزل مو مطابق للبصمة — انحذف.')
        os.replace(temp, target)
        return target
    except UpdateError:
        temp.unlink(missing_ok=True)
        raise
    except (URLError, OSError) as error:
        temp.unlink(missing_ok=True)
        raise UpdateError('التنزيل وقف بالنص.') from error


def stage(release, progress=None):
    """ينزّل النسخة الجديدة بمجلدها ويتحقق منها. ما يلمس الـexe الشغال."""
    target = staged_exe(release['version'])
    if target.is_file() and target.stat().st_size > 0 and sha256_file(target) == release['sha256']:
        return target
    return download(release, target, progress)


def installed_versions():
    found = []
    try:
        for folder in versions_dir().glob('*'):
            exe = folder / EXE_NAME
            if exe.is_file() and exe.stat().st_size > 0:
                found.append((folder.name, exe))
    except OSError:
        return []
    found.sort(key=lambda item: version_tuple(item[0]), reverse=True)
    return found


def newest_staged(current):
    for version, exe in installed_versions():
        if is_newer(version, current):
            return version, exe
    return None


def launch_staged(current, argv=None):
    """يشغّل النسخة الجديدة من مجلدها. البرنامج الحالي يكمل/يسكّر بعدها."""
    global LAST_ERROR
    LAST_ERROR = ''
    if running_exe() is None:
        return False
    args = list(argv if argv is not None else sys.argv)
    if any(str(arg).startswith('--handoff') for arg in args):
        return False
    found = newest_staged(current)
    if not found:
        return False
    version, exe = found
    try:
        child = subprocess.Popen([str(exe), '--handoff=' + str(current)],
                                 close_fds=True, cwd=str(Path(exe).parent))
    except OSError:
        LAST_ERROR = f'النسخة {version} ما فتحت — بقينا على الحالية.'
        return False
    poll = getattr(child, 'poll', None)
    if poll is not None:
        deadline = time.time() + 1.5
        while time.time() < deadline:
            if poll() is not None:
                LAST_ERROR = f'النسخة {version} ما فتحت — بقينا على الحالية.'
                return False
            time.sleep(0.1)
    return True


def prune(keep=2):
    folders = installed_versions()
    for name, exe in folders[keep:]:
        try:
            shutil.rmtree(exe.parent)
        except OSError:
            pass
