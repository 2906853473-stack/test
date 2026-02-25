const express = require('express');
const multer = require('multer');
const fs = require('fs');
const path = require('path');

const app = express();
const UPLOAD_DIR = path.join(__dirname, 'uploads');

if (!fs.existsSync(UPLOAD_DIR)) fs.mkdirSync(UPLOAD_DIR);

const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    const dir = path.join(UPLOAD_DIR, req.query.path || '');
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    cb(null, dir);
  },
  filename: (req, file, cb) => cb(null, Buffer.from(file.originalname, 'latin1').toString('utf8'))
});
const upload = multer({ storage });

app.use(express.static('public'));
app.use(express.json());

function safePath(p) {
  const resolved = path.resolve(UPLOAD_DIR, p || '');
  if (!resolved.startsWith(UPLOAD_DIR)) throw new Error('Invalid path');
  return resolved;
}

// 列出文件
app.get('/api/files', (req, res) => {
  try {
    const dir = safePath(req.query.path || '');
    const items = fs.readdirSync(dir).map(name => {
      const stat = fs.statSync(path.join(dir, name));
      return { name, isDir: stat.isDirectory(), size: stat.size, mtime: stat.mtime };
    });
    res.json(items);
  } catch (e) { res.status(400).json({ error: e.message }); }
});

// 上传文件
app.post('/api/upload', upload.array('files'), (req, res) => {
  res.json({ ok: true });
});

// 下载文件
app.get('/api/download', (req, res) => {
  try {
    const file = safePath(req.query.path);
    res.download(file);
  } catch (e) { res.status(400).json({ error: e.message }); }
});

// 删除文件/目录
app.delete('/api/delete', (req, res) => {
  try {
    const target = safePath(req.body.path);
    const stat = fs.statSync(target);
    if (stat.isDirectory()) fs.rmSync(target, { recursive: true });
    else fs.unlinkSync(target);
    res.json({ ok: true });
  } catch (e) { res.status(400).json({ error: e.message }); }
});

// 新建文件夹
app.post('/api/mkdir', (req, res) => {
  try {
    const dir = safePath(req.body.path);
    fs.mkdirSync(dir, { recursive: true });
    res.json({ ok: true });
  } catch (e) { res.status(400).json({ error: e.message }); }
});

// 重命名
app.post('/api/rename', (req, res) => {
  try {
    const from = safePath(req.body.from);
    const to = safePath(req.body.to);
    fs.renameSync(from, to);
    res.json({ ok: true });
  } catch (e) { res.status(400).json({ error: e.message }); }
});

app.listen(3000, () => console.log('File Manager running at http://localhost:3000'));
