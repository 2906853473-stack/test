#!/usr/bin/env python3
import os, json, shutil, mimetypes, re
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)

def safe_path(p):
    resolved = os.path.realpath(os.path.join(UPLOAD_DIR, p.lstrip('/')))
    if not resolved.startswith(os.path.realpath(UPLOAD_DIR)):
        raise ValueError('Invalid path')
    return resolved

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        path = parsed.path

        if path == '/' or path == '/index.html':
            self.serve_static('public/index.html')
        elif path.startswith('/api/files'):
            self.api_list(qs.get('path', [''])[0])
        elif path.startswith('/api/download'):
            self.api_download(qs.get('path', [''])[0])
        else:
            self.send_response(404); self.end_headers()

    def serve_static(self, filepath):
        try:
            with open(filepath, 'rb') as f:
                data = f.read()
            mime = mimetypes.guess_type(filepath)[0] or 'text/plain'
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', len(data))
            self.end_headers()
            self.wfile.write(data)
        except FileNotFoundError:
            self.send_response(404); self.end_headers()

    def api_list(self, rel):
        try:
            d = safe_path(rel)
            items = []
            for name in os.listdir(d):
                fp = os.path.join(d, name)
                st = os.stat(fp)
                items.append({'name': name, 'isDir': os.path.isdir(fp),
                               'size': st.st_size, 'mtime': st.st_mtime * 1000})
            self.send_json(items)
        except Exception as e:
            self.send_json({'error': str(e)}, 400)

    def api_download(self, rel):
        try:
            fp = safe_path(rel)
            name = os.path.basename(fp)
            with open(fp, 'rb') as f:
                data = f.read()
            mime = mimetypes.guess_type(fp)[0] or 'application/octet-stream'
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Disposition', f'attachment; filename="{name}"')
            self.send_header('Content-Length', len(data))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            self.send_json({'error': str(e)}, 400)

    def do_POST(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        path = parsed.path
        ct = self.headers.get('Content-Type', '')

        if path == '/api/upload':
            self.api_upload(qs.get('path', [''])[0], ct)
        elif path == '/api/mkdir':
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            try:
                os.makedirs(safe_path(body['path']), exist_ok=True)
                self.send_json({'ok': True})
            except Exception as e:
                self.send_json({'error': str(e)}, 400)
        elif path == '/api/rename':
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            try:
                os.rename(safe_path(body['from']), safe_path(body['to']))
                self.send_json({'ok': True})
            except Exception as e:
                self.send_json({'error': str(e)}, 400)
        else:
            self.send_response(404); self.end_headers()

    def api_upload(self, rel_dir, ct):
        try:
            dest = safe_path(rel_dir)
            os.makedirs(dest, exist_ok=True)
            length = int(self.headers['Content-Length'])
            data = self.rfile.read(length)
            # 解析 boundary
            m = re.search(r'boundary=([^\s;]+)', ct)
            if not m: raise ValueError('No boundary')
            boundary = ('--' + m.group(1)).encode()
            parts = data.split(boundary)
            for part in parts[1:-1]:
                # 分离头部和内容
                if part.startswith(b'\r\n'): part = part[2:]
                if part.endswith(b'\r\n'): part = part[:-2]
                header_end = part.find(b'\r\n\r\n')
                if header_end == -1: continue
                headers = part[:header_end].decode('utf-8', errors='replace')
                content = part[header_end+4:]
                fn_m = re.search(r'filename="([^"]*)"', headers)
                if not fn_m: continue
                filename = fn_m.group(1)
                with open(os.path.join(dest, filename), 'wb') as out:
                    out.write(content)
            self.send_json({'ok': True})
        except Exception as e:
            self.send_json({'error': str(e)}, 400)

    def do_DELETE(self):
        if urlparse(self.path).path == '/api/delete':
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            try:
                target = safe_path(body['path'])
                if os.path.isdir(target): shutil.rmtree(target)
                else: os.remove(target)
                self.send_json({'ok': True})
            except Exception as e:
                self.send_json({'error': str(e)}, 400)

if __name__ == '__main__':
    print('File Manager running at http://localhost:3000')
    HTTPServer(('', 3000), Handler).serve_forever()
