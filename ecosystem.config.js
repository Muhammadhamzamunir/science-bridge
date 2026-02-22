module.exports = {
  apps: [
    {
      name: 'main-app',
      cwd: './apps/main',
      script: 'npm',
      args: 'run dev',
      watch: true,
      env: {
        NODE_ENV: 'development',
        PORT: 3000
      }
    },
    {
      name: 'ask-bridge',
      cwd: './apps/askBridge',
      script: 'uvicorn',
      args: 'main:app --reload --port 8001',
      interpreter: 'python3',
      watch: true,
      env: {
        PYTHONUNBUFFERED: 'true'
      }
    },
  ]
}
