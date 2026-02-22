#!/usr/bin/env python3
import subprocess
import sys
import os
import signal
from concurrent.futures import ThreadPoolExecutor
import argparse
from typing import Dict, Optional, List
import time
from dataclasses import dataclass
import json
from pathlib import Path
import venv
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

# Service configurations
@dataclass
class ServiceConfig:
    name: str
    port: int
    install_cmd: list
    run_cmd: list
    directory: str
    is_python: bool = False
    venv_path: Optional[str] = None
    health_check_url: Optional[str] = None

SERVICES = {
    "askbridge": ServiceConfig(
        name="AskBridge AI Service",
        port=6942,
        install_cmd=["pip", "install", "-r", "requirements.txt"],
        run_cmd=["python", "-m", "uvicorn", "main:app", "--reload", "--port", "6942"],
        directory="apps/askBridge",
        is_python=True,
        venv_path="venv",
        health_check_url="http://localhost:6942/"
    ),
    "diligencebridge": ServiceConfig(
        name="DiligenceBridge Service",
        port=6950,
        install_cmd=["pip", "install", "-r", "requirements.txt"],
        run_cmd=["python", "-m", "uvicorn", "main:app", "--reload", "--port", "6950"],
        directory="apps/diligenceBridge",
        is_python=True,
        venv_path="venv",
        health_check_url="http://localhost:6950/"
    ),
    "main": ServiceConfig(
        name="Main Node.js Service",
        port=3001,
        install_cmd=["npm", "install"],
        run_cmd=["npm", "run", "dev"],
        directory="apps/main",
        is_python=False,
        venv_path=None,
        health_check_url="http://localhost:3001/"
    ),
}


def print_header(verbose: bool):
    print("\n" + "="*50)
    print("ScienceBridge Development Environment")
    print("="*50)
    if verbose:
        print("\nAvailable Services:")
        for key, service in SERVICES.items():
            print(f"• {service.name} ({key})")
            print(f"  - Port: {service.port}")
            print(f"  - Directory: {service.directory}")
            if service.is_python:
                print(f"  - Virtual Environment: {service.venv_path}")
        print("\n" + "="*50 + "\n")

def check_port(port: int) -> bool:
    """Check if a port is in use."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0

def get_venv_python(venv_path: str) -> str:
    """Get the path to the Python executable in the virtual environment."""
    if sys.platform == "win32":
        return os.path.join(venv_path, "Scripts", "python.exe")
    return os.path.join(venv_path, "bin", "python")

def setup_python_venv(service: ServiceConfig, verbose: bool) -> str:
    """Set up Python virtual environment for a service."""
    venv_path = os.path.join(service.directory, service.venv_path)
    
    # Create venv if it doesn't exist
    if not os.path.exists(venv_path):
        if verbose:
            print(f"🔧 Creating virtual environment in {venv_path}...")
        venv.create(venv_path, with_pip=True)
    
    python_path = get_venv_python(venv_path)
    
    if not os.path.exists(python_path):
        raise Exception(f"Failed to find Python in virtual environment: {python_path}")
    
    return python_path

def get_venv_run_command(service: ServiceConfig, venv_python: str) -> List[str]:
    """Get the correct run command for a Python service using virtual environment."""
    if service.run_cmd[0] == "python":
        return [venv_python] + service.run_cmd[1:]
    elif service.run_cmd[0] == "uvicorn":
        return [venv_python, "-m", "uvicorn"] + service.run_cmd[1:]
    return service.run_cmd

def run_service(service: ServiceConfig, verbose: bool) -> subprocess.Popen:
    """Run a single service with proper error handling and status reporting."""
    if check_port(service.port):
        print(f"\n⚠️  Warning: Port {service.port} is already in use!")
        response = input(f"Do you want to continue starting {service.name}? (y/N): ")
        if response.lower() != 'y':
            print(f"❌ Skipping {service.name}")
            return None

    if verbose:
        print(f"\n📦 Setting up {service.name}...")
        print(f"📂 Directory: {service.directory}")
        print(f"🔌 Port: {service.port}")
    else:
        print(f"\n🚀 Starting {service.name}...")

    # Save current directory
    original_dir = os.getcwd()
    
    try:
        # Change to service directory
        os.chdir(service.directory)
        
        if service.is_python:
            # Set up virtual environment
            venv_python = setup_python_venv(service, verbose)
            
            # Install dependencies using venv pip
            if verbose:
                print(f"\n⚙️  Installing dependencies in virtual environment...")
                subprocess.run([venv_python, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
            else:
                subprocess.run([venv_python, "-m", "pip", "install", "-r", "requirements.txt"], 
                             check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # Get the correct run command using the virtual environment
            run_cmd = get_venv_run_command(service, venv_python)
        else:
            # Install dependencies
            if verbose:
                print(f"\n⚙️  Installing dependencies...")
                subprocess.run(service.install_cmd, check=True)
            else:
                subprocess.run(service.install_cmd, check=True, 
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            run_cmd = service.run_cmd
        
        # Start service
        if verbose:
            print(f"\n🚀 Starting {service.name}...")
            print(f"Running command: {' '.join(run_cmd)}")
            process = subprocess.Popen(run_cmd)
        else:
            process = subprocess.Popen(run_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
        print(f"✅ {service.name} started successfully")
        if verbose:
            print(f"📝 Logs will appear below...")
        
        return process
    
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Failed to start {service.name}")
        if verbose:
            print(f"Error: {str(e)}")
        return None
    
    except Exception as e:
        print(f"\n❌ Unexpected error starting {service.name}")
        if verbose:
            print(f"Error: {str(e)}")
        return None
    
    finally:
        # Restore original directory
        os.chdir(original_dir)

def run_all_services(verbose: bool):
    """Run all services concurrently with proper process management."""
    print_header(verbose)
    processes = []
    try:
        for service in SERVICES.values():
            process = run_service(service, verbose)
            if process:
                processes.append(process)
        if not processes:
            print("\n❌ No services were started successfully")
            return
        print("\n✨ All services started! Press Ctrl+C to stop all services.\n")
        for process in processes:
            process.wait()
    except KeyboardInterrupt:
        print("\n\n🛑 Stopping all services...")
        for process in processes:
            if process:
                process.send_signal(signal.SIGINT)
        print("👋 Goodbye!")
        sys.exit(0)

def save_service_info():
    """Save service information to a JSON file."""
    info = {name: {
        "name": service.name,
        "port": service.port,
        "directory": service.directory,
        "health_check_url": service.health_check_url,
        "is_python": service.is_python,
        "venv_path": service.venv_path if service.is_python else None
    } for name, service in SERVICES.items()}
    
    with open("service_info.json", "w") as f:
        json.dump(info, f, indent=2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run ScienceBridge development environment",
        formatter_class=argparse.RawTextHelpFormatter
    )
    
    parser.add_argument(
        "--app",
        choices=["all"] + list(SERVICES.keys()),
        default="all",
        help="Specify which app to run:\n" +
             "\n".join(f"  - {key}: {service.name}" 
                      for key, service in SERVICES.items()) +
             "\n  - all: Run all services (default)"
    )
    
    parser.add_argument(
        "--save-info",
        action="store_true",
        help="Save service information to service_info.json"
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Show detailed logs and progress information"
    )
    
    args = parser.parse_args()
    
    try:
        if args.save_info:
            save_service_info()
            print("✅ Service information saved to service_info.json")
        
        if args.app == "all":
            run_all_services(args.verbose)
        else:
            service = SERVICES[args.app]
            process = run_service(service, args.verbose)
            if process:
                process.wait()
                
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
        sys.exit(0)