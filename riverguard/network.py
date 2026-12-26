"""Bounded, TLS-verified HTTP and range reads for cloud-optimised GeoTIFFs.

Raster reads use Requests too, so the catalogue, metadata and imagery all use
one configured certificate bundle. Certificate verification is never disabled.
"""
import io
import os
from collections import OrderedDict
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def session():
    client = requests.Session()
    client.verify = os.environ.get('RG_CA_BUNDLE') or os.environ.get('REQUESTS_CA_BUNDLE') or True
    retry = Retry(total=2, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=['GET'])
    client.mount('https://', HTTPAdapter(max_retries=retry))
    client.headers['User-Agent'] = 'RiverGuard-Student-Prototype/2.0'
    return client


class RangeReader(io.RawIOBase):
    """Seekable HTTPS reader with a bounded cache; never downloads a whole tile."""
    BLOCK = 128 * 1024

    def __init__(self, url, client):
        super().__init__()
        self.url, self.client, self.pos = url, client, 0
        self.cache = OrderedDict()
        with client.get(url, headers={'Range': 'bytes=0-0'}, timeout=(10, 40), stream=True) as response:
            response.raise_for_status()
            value = response.headers.get('Content-Range', '')
            if response.status_code != 206 or '/' not in value:
                raise OSError('Imagery server must support HTTP byte ranges')
            self.size = int(value.rsplit('/', 1)[1])

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos

    def seek(self, offset, whence=0):
        position = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        if whence not in (0, 1, 2) or position < 0:
            raise ValueError('Invalid raster seek')
        self.pos = position
        return position

    def read(self, size=-1):
        self._checkClosed()
        size = max(0, self.size - self.pos) if size < 0 else min(size, max(0, self.size-self.pos))
        if size > 64 * 1024 * 1024:
            raise OSError('Raster read exceeded the 64 MB safety limit')
        result = bytearray()
        while size:
            block = self.pos // self.BLOCK
            if block not in self.cache:
                start = block * self.BLOCK
                end = min(start+self.BLOCK, self.size)-1
                with self.client.get(self.url, headers={'Range': f'bytes={start}-{end}'}, timeout=(10,40), stream=True) as response:
                    response.raise_for_status()
                    if response.status_code != 206:
                        raise OSError('Imagery server did not honour the byte-range request')
                    payload = response.raw.read(end-start+2)
                    if len(payload) != end-start+1:
                        raise OSError('Incomplete raster byte range')
                    self.cache[block] = payload
                if len(self.cache) > 32: self.cache.popitem(last=False)
            self.cache.move_to_end(block)
            offset = self.pos % self.BLOCK
            chunk = self.cache[block][offset:offset+size]
            if not chunk: raise OSError('Empty raster byte range')
            result.extend(chunk); self.pos += len(chunk); size -= len(chunk)
        return bytes(result)

    def readinto(self, buffer):
        data = self.read(len(buffer)); buffer[:len(data)] = data; return len(data)

    def close(self):
        self.cache.clear()
        super().close()
