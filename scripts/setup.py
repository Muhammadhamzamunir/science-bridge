#!/usr/bin/env python3
import subprocess
import os
import sys
from pathlib import Path

def setup_node_environment():
    os.chdir("apps/main")
    print("Setting up Node.js environment...")
    subprocess.run(["npm", "install"], check=True)
    os.chdir("../..")

def setup_python_environment():
    print("Setting up Python environment...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)

def setup_all():
    root_dir = Path(__file__).parent.parent
    os.chdir(root_dir)
    
    try:
        setup_python_environment()
        setup_node_environment()
        print("All dependencies installed successfully!")
    except subprocess.CalledProcessError as e:
        print(f"Error setting up dependencies: {e}")
        sys.exit(1)

if __name__ == "__main__":
    setup_all()
