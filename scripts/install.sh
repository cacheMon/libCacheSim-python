#!/bin/bash
set -euo pipefail

function usage() {
    echo "Usage: $0 [options]"
    echo "Options:"
    echo "  -h, --help    Show this help message"
    echo "  -b, --build-wheels   Build the Python wheels"
    echo "  -a, --all   Install with optional dependencies for development"
    exit 1
}
# Parse command line arguments
BUILD_WHEELS=0
CMAKE_ARGS=""

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            usage
            ;;
        -b|--build-wheels)
            BUILD_WHEELS=1
            shift
            ;;
        -a|--all)
            CMAKE_ARGS="-DENABLE_LRB=ON -DENABLE_GLCACHE=ON -DENABLE_3L_CACHE=ON"
            BUILD_WHEELS=0
            shift
            ;;
        *)
            echo "Unknown option: $1"
            usage
            ;;
    esac
done

# Check out the libCacheSim commit this repo pins. Do not pass --remote: that
# moves the submodule to upstream's latest commit, so the build would no longer
# match the version this package was tested against.
if ! git submodule update --init --recursive; then
  echo "Error: git submodule update failed"
  exit 1
fi

# Prefer uv: it installs into a virtual environment (.venv, created if needed)
# instead of the system Python, which recent Homebrew and Debian/Ubuntu Pythons
# refuse to modify ("externally-managed-environment").
if command -v uv >/dev/null 2>&1; then
    if [[ -z "${VIRTUAL_ENV:-}" ]]; then
        [[ -d .venv ]] || uv venv --seed
        source .venv/bin/activate
    fi
    PYTHON_CMD="python"
    PIP_CMD="uv pip"
else
    # Detect Python command
    PYTHON_CMD=""
    if command -v python3 >/dev/null 2>&1; then
        PYTHON_CMD="python3"
    elif command -v python >/dev/null 2>&1; then
        PYTHON_CMD="python"
    else
        echo "Error: python is not installed. Please install Python 3 and try again."
        exit 1
    fi
    PIP_CMD="$PYTHON_CMD -m pip"
fi

echo "Using Python command: $PYTHON_CMD ($PIP_CMD)"
$PYTHON_CMD scripts/sync_version.py
CMAKE_ARGS=$CMAKE_ARGS $PIP_CMD install -e ".[dev]" -v

# Test that the import works
echo "Testing import..."
$PYTHON_CMD -c "import libcachesim"

# Run tests
$PIP_CMD install pytest
$PYTHON_CMD -m pytest tests
if [[ "$CMAKE_ARGS" == *"-DENABLE_LRB=ON"* && "$CMAKE_ARGS" == *"-DENABLE_GLCACHE=ON"* && "$CMAKE_ARGS" == *"-DENABLE_3L_CACHE=ON"* ]]; then
    echo "Running tests for optional eviction algos..."
    $PYTHON_CMD -m pytest tests -m "optional"
fi

# Build wheels if requested
if [[ $BUILD_WHEELS -eq 1 ]]; then
    echo "--- Building Python wheels for distribution ---"

    # --- Environment and dependency checks ---
    echo "Checking dependencies: python3, pip, docker, cibuildwheel..."

    if ! command -v python3 >/dev/null 2>&1; then
        echo "Error: python3 is not installed. Please install it and run this script again."
        exit 1
    fi

    if ! python3 -m pip --version >/dev/null 2>&1; then
        echo "Error: pip for python3 is not available. Please install it."
        exit 1
    fi

    if ! command -v docker >/dev/null 2>&1; then
        echo "Error: docker is not installed. Please install it and ensure the docker daemon is running."
        exit 1
    fi

    # Check if user can run docker without sudo, otherwise use sudo
    SUDO_CMD=""
    if ! docker ps >/dev/null 2>&1; then
        echo "Warning: Current user cannot run docker. Trying with sudo."
        if sudo docker ps >/dev/null 2>&1; then
            SUDO_CMD="sudo"
        else
            echo "Error: Failed to run docker, even with sudo. Please check your docker installation and permissions."
            exit 1
        fi
    fi

    if ! python3 -m cibuildwheel --version >/dev/null 2>&1; then
        echo "cibuildwheel not found, installing..."
        python3 -m pip install cibuildwheel
    fi

    echo "Dependency check completed."

    # --- Run cibuildwheel ---
    # The project to build is specified as an argument.
    # cibuildwheel should be run from the repository root.
    # The output directory will be 'wheelhouse/' by default.
    echo "Starting the wheel build process for Linux..."
    ${SUDO_CMD} python3 -m cibuildwheel --platform linux .

    echo "Build process completed successfully. Wheels are in the 'wheelhouse' directory."
fi