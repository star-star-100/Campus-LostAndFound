const path = require('node:path')
const { spawnSync } = require('node:child_process')

const backend = path.join(__dirname, '..', 'backend')
const python = process.env.CAMPUS_PYTHON || path.join(backend, '.venv', 'Scripts', 'python.exe')
const result = spawnSync(python, [
  '-m', 'PyInstaller', '--noconfirm', '--onedir', '--console', '--name', 'campus-service',
  '--workpath', 'dist/build', '--distpath', 'dist', '--specpath', 'dist',
  '--add-data', path.join(backend, 'migrations') + ':migrations',
  '--add-data', path.join(backend, 'demo_assets') + ':demo_assets',
  '--add-data', path.join(backend, '..', 'database', 'triggers.sql') + ':sql',
  '--hidden-import', 'uvicorn.loops.asyncio',
  '--hidden-import', 'uvicorn.protocols.http.h11_impl',
  '--hidden-import', 'uvicorn.protocols.websockets.websockets_sansio_impl',
  '--hidden-import', 'uvicorn.lifespan.on',
  '--hidden-import', 'sqlalchemy.dialects.mysql.pymysql',
  '--hidden-import', 'sqlalchemy.dialects.sqlite.pysqlite',
  '--collect-submodules', 'alembic.ddl',
  path.join(backend, 'desktop_server.py'),
], { cwd: backend, stdio: 'inherit', windowsHide: true })
if (result.error) console.error(result.error.message)
process.exit(result.status ?? 1)
