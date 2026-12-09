const { spawnSync } = require('node:child_process')
const { existsSync } = require('node:fs')
const path = require('node:path')

const root = path.join(__dirname, '..')
const backend = path.join(root, 'backend')
const frontend = path.join(root, 'frontend', 'dist-web')
const data = path.join(root, 'storage', 'web-demo')
const python = process.env.CAMPUS_PYTHON || path.join(backend, '.venv',
  ...(process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python']))
const [port = '8088', ...extra] = process.argv.slice(2)

if (extra.length || !/^\d{1,5}$/.test(port) || Number(port) < 1024 || Number(port) > 65535) {
  console.error('请提供 1024 至 65535 之间的端口，例如 npm run start:web -- 8089。')
  process.exit(1)
}
if (!existsSync(path.join(frontend, 'index.html'))) {
  console.error('请先运行 npm run build:web。')
  process.exit(1)
}

const env = {
  ...process.env,
  CAMPUS_DATA_DIR: data,
  CAMPUS_DATABASE_URL: '',
  CAMPUS_LAB_DATABASE_URL: '',
  CAMPUS_MEDIA_DIR: path.join(data, 'media'),
  CAMPUS_FRONTEND_DIR: frontend,
  CAMPUS_WEB_HISTORY: '1',
  CAMPUS_DESKTOP_KEY: '',
  CAMPUS_DEMO: '1',
  CAMPUS_REQUIRE_REVIEW: '0',
  CAMPUS_SECURE_COOKIE: '0',
  PYTHONUTF8: '1',
}

function run(args) {
  const result = spawnSync(python, args, { cwd: backend, env, stdio: 'inherit', windowsHide: true })
  if (result.error?.code === 'ENOENT') console.error('找不到后端 Python。请先按 README 创建 backend/.venv 并安装依赖。')
  else if (result.error) console.error(result.error.message)
  if (result.status !== 0) process.exit(result.status ?? 1)
}

run(['manage.py', '--seed-demo'])
console.log(`拾回网页版 · http://127.0.0.1:${Number(port)}`)
run(['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', port, '--ws', 'websockets-sansio', '--no-proxy-headers'])
