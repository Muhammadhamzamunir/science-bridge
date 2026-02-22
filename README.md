# ScienceBridge Backend Monorepo

This is a monorepo containing all backend services for ScienceBridge. The project uses a modular architecture where each service lives in its own directory under `apps/`.

## Current Services

- `apps/main` - Main Node.js backend service (Port: 3000)
- `apps/askBridge` - AI-powered chat assistant service (Port: 6942)
- `apps/diligenceBridge` - Due-diligence report generation service (Port: 8000)

## Project Structure

```
ScienceBridge_BE/
├── apps/                  # All applications live here
│   ├── main/             # Node.js main service
│   ├── askBridge/        # Python AI chat service
│   └── diligenceBridge/  # Python diligence report service (FastAPI + Celery)
├── shared/               # Shared utilities used across apps
├── scripts/              # Project management scripts
│   └── setup.py          # Dependencies setup script
├── run.py                # Main run script
├── ecosystem.config.js   # PM2 process management config
└── requirements.txt      # Shared Python dependencies
```

## Getting Started

1. **Setup Dependencies**:
   ```bash
   # Install all dependencies for all apps
   ./scripts/setup.py
   ```

2. **Running the Services**:
   ```bash
   # Run all services (minimal output)
   ./run.py

   # Run all services with detailed logs
   ./run.py --verbose

   # Run specific service
   ./run.py --app node      # Run main Node.js service
   ./run.py --app askbridge # Run AskBridge service

   # Run specific service with logs
   ./run.py --app askbridge --verbose
   ```

   Run Script Options:
   - `--app`: Specify which app to run (`all`, `node`, `askbridge`)
   - `--verbose` or `-v`: Show detailed logs and progress information
   - `--save-info`: Save service information to service_info.json

   Output Modes:
   - **Normal Mode** (default):
     ```
     ==================================================
     ScienceBridge Development Environment
     ==================================================

     🚀 Starting AskBridge AI Service...
     ✅ AskBridge AI Service started successfully
     ```

   - **Verbose Mode** (`--verbose`):
     ```
     ==================================================
     ScienceBridge Development Environment
     ==================================================
     Available Services:
     • AskBridge AI Service (askbridge)
       - Port: 6942
       - Directory: apps/askBridge
       - Virtual Environment: venv
     ==================================================

     📦 Setting up AskBridge AI Service...
     📂 Directory: apps/askBridge
     🔌 Port: 6942

     ⚙️  Installing dependencies...
     [dependency installation logs]

     🚀 Starting AskBridge AI Service...
     Running command: [command details]
     ✅ AskBridge AI Service started successfully
     📝 Logs will appear below...
     [service logs]
## Local Development: DiligenceBridge

```bash
# Start Redis (separate terminal)
redis-server

# Start Celery worker (from repo root)
celery -A apps.diligenceBridge.worker.task_queue.celery_app worker --loglevel=info
```

### DiligenceBridge API Key
- Protects `/run`, `/:job_id/stream`, and `/reports/*` endpoints.
- Configure via env var `DILIGENCE_API_KEY`.
- Generate and set in `.env`:
  ```bash
  python3 scripts/diligence_key.py --print
  ```
- Call a protected endpoint locally:
  ```bash
  export DILIGENCE_API_KEY=$(python3 scripts/diligence_key.py --print | tail -n1)
  curl -H "X-API-Key: $DILIGENCE_API_KEY" \
    -H 'Content-Type: application/json' \
    -d '{"IpId":"123","userId":"u1"}' \
    https://api.sciencebridge.dev/run
  ```

3. **Production Deployment**:
   ```bash
   # Using PM2
   pm2 start ecosystem.config.js
   ```

   ## Public Deployment (api.sciencebridge.dev)

   - DNS:
      - Create an A record for `api.sciencebridge.dev` pointing to your server IP.

   - Reverse proxy (nginx):
      - handled on separate VPS instance owned by ScienceBridge

   - Verify:
      - `curl -I https://api.sciencebridge.dev/health` should return 200.
      - If CORS is needed temporarily: set `ENABLE_CORS=true` in the API service.

   ### DiligenceBridge API Key
   - Protects `/run`, `/:job_id/stream`, and `/reports/*` endpoints.
    - Configure via env var `DILIGENCE_API_KEY` (compose already passes it if set).
    - Example:
       ```bash
       export DILIGENCE_API_KEY=change-me-strong-key
       # or generate and set it in .env
       python3 scripts/diligence_key.py --print

       # Call protected endpoint
       curl -H "X-API-Key: $DILIGENCE_API_KEY" \
          -H 'Content-Type: application/json' \
          -d '{"IpId":"123","userId":"u1"}' \
          https://api.sciencebridge.dev/run
       ```

       alternatively, you can run diligence_bridge.py script to configure API keys
      ```
      python3 scripts/setup.py
      ```

      

   ### Portainer build error: "open Dockerfile: no such file or directory"
   - Cause: Portainer’s build context may not include the repo root where `Dockerfile` lives.
   - Fix options:
     1) Use an image-only compose override:
        - Push an image: `docker build -t <registry>/diligencebridge:latest . && docker push <registry>/diligencebridge:latest`
        - In Portainer, deploy with both files: `docker-compose.yml` and `docker-compose.image.yml`
     2) Ensure build context is the repo root:
        - In the stack editor, set `build.context: .` and confirm the Dockerfile exists at that path from Portainer’s perspective.

## Adding a New Service

### 1. Create Your App Directory

Create a new directory under `apps/`:
```bash
mkdir apps/your-service
```

### 2. Update Run Script

Modify `run.py` to include your service. Add a new configuration:

```python
SERVICES = {
    # ... existing services ...
    "your-service": ServiceConfig(
        name="Your Service Name",
        port=8000,
        install_cmd=["your-package-manager", "install"],
        run_cmd=["your-start-command"],
        directory="apps/your-service",
        is_python=True,  # Set to True for Python services
        venv_path="venv",  # Required for Python services
        health_check_url="http://localhost:8000/health"
    )
}
```

### 3. Update Dependency Management

Modify `scripts/setup.py` to handle your service's dependencies:

```python
def setup_your_service():
    os.chdir("apps/your-service")
    print("Setting up your service environment...")
    # Add your dependency installation commands
    subprocess.run(["your-package-manager", "install"], check=True)
    os.chdir("../..")

def setup_all():
    root_dir = Path(__file__).parent.parent
    os.chdir(root_dir)
    
    try:
        setup_python_environment()
        setup_node_environment()
        setup_your_service()  # Add this line
        print("All dependencies installed successfully!")
    except subprocess.CalledProcessError as e:
        print(f"Error setting up dependencies: {e}")
        sys.exit(1)
```

### 4. Add PM2 Configuration

Add your service to `ecosystem.config.js`:

```javascript
module.exports = {
  apps: [
    // ... existing apps ...
    {
      name: 'your-service',
      cwd: './apps/your-service',
      script: 'your-start-command',
      watch: true,
      env: {
        // Your environment variables
      }
    }
  ]
}
```

### 5. Environment Variables

If your service needs environment variables:
1. Add them to `.env.example`
2. Document them in your service's README
3. Update the shared environment setup if needed

## Best Practices

1. **Service Independence**:
   - Each service should be self-contained
   - Use the `shared/` directory for common utilities
   - Document service-specific requirements

2. **Dependencies**:
   - Keep dependencies up to date
   - Use lock files (package-lock.json, requirements.txt, etc.)
   - Document any system requirements

3. **Configuration**:
   - Use environment variables for configuration
   - Keep sensitive data out of version control
   - Document all configuration options

4. **Development**:
   - Use consistent code formatting
   - Write tests for your service
   - Update documentation when adding features

## Service Ports

- Main Node.js service: Port 3000
- AskBridge service: Port 6942
- Add your service's port here

## Troubleshooting

1. **Port Conflicts**:
   - Check if ports are already in use
   - Modify the port in your service's configuration

2. **Dependency Issues**:
   - Run `./scripts/setup.py` to reinstall dependencies
   - Check your service's package manager is installed

3. **Process Management**:
   - Use `pm2 logs` to check service logs
   - Use `pm2 list` to see running processes

4. **Python Imports**:
   - If `apps.diligenceBridge` (or `apps.diligence.*`) modules fail to resolve when running locally, set your `PYTHONPATH` to the repo root:
     ```bash
     export PYTHONPATH=$(pwd)
     ```

## Repository Structure and Contributing

### Branch Strategy

```
Main Repository (ScienceBridge_BE)
├── main           # Production branch
└── staging        # Integration branch

Service Repositories (e.g., ASKBRIDGE-MAIN)
├── main          # Service-specific main branch
└── feature/*     # Feature branches
```

### Development Workflow

1. **Repository Structure**:
   - Each service has its own dedicated repository (e.g., ASKBRIDGE-MAIN)
   - The monorepo (ScienceBridge_BE) integrates all services

2. **Branch Hierarchy**:
   - ScienceBridge_BE has two primary branches:
     - `main`: Production-ready code
     - `staging`: Integration and testing

3. **Development Process**:
   a. Service-Level Development:
      - Create feature branches in service repository (e.g., ASKBRIDGE-MAIN)
      - Develop and test features
      - Merge feature branches into service's main branch

   b. Integration Process:
      - Once service changes are stable in service's main branch
      - Merge service's main branch into ScienceBridge_BE's staging branch
      - Test integration in staging
      - Create PR from staging to main in ScienceBridge_BE

4. **Important Rules**:
   - PRs to ScienceBridge_BE's main branch must come only from staging
   - No direct commits to main or staging branches
   - All feature development happens in service-specific repositories
   - Integration testing must be completed in staging before merging to main# science-bridge
