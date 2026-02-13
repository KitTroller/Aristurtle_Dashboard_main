#!/bin/bash

###############################################################################
# ROS2 Rosbag Manager - Server Setup Script
#
# This script automates the deployment of the Rosbag Manager on Ubuntu 22.04
#
# Usage: sudo ./setup_server.sh
###############################################################################

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
APP_DIR="/opt/rosbag-manager"
APP_USER="rosbag"
BACKEND_PORT=8000
FRONTEND_PORT=5173

###############################################################################
# Helper Functions
###############################################################################

print_header() {
    echo -e "${BLUE}================================================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}================================================================${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

check_root() {
    if [ "$EUID" -ne 0 ]; then
        print_error "This script must be run as root (use sudo)"
        exit 1
    fi
}

check_ubuntu_version() {
    if [ ! -f /etc/lsb-release ]; then
        print_error "This script is designed for Ubuntu"
        exit 1
    fi

    source /etc/lsb-release
    if [ "$DISTRIB_RELEASE" != "22.04" ]; then
        print_warning "This script is tested on Ubuntu 22.04. You're running $DISTRIB_RELEASE"
        read -p "Continue anyway? (y/N) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
}

###############################################################################
# Installation Functions
###############################################################################

install_system_dependencies() {
    print_header "Installing System Dependencies"

    # Update package lists
    echo "Updating package lists..."
    apt-get update

    # Install basic dependencies
    echo "Installing basic dependencies..."
    apt-get install -y \
        software-properties-common \
        curl \
        wget \
        git \
        build-essential \
        python3 \
        python3-pip \
        python3-venv \
        sqlite3

    print_success "System dependencies installed"
}

install_ros2() {
    print_header "Installing ROS2 Humble"

    # Check if ROS2 already installed
    if [ -f /opt/ros/humble/setup.bash ]; then
        print_warning "ROS2 Humble already installed, skipping..."
        return
    fi

    # Add ROS2 GPG key
    echo "Adding ROS2 repository..."
    curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg

    # Add ROS2 repository
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | tee /etc/apt/sources.list.d/ros2.list > /dev/null

    # Update and install ROS2
    apt-get update
    apt-get install -y ros-humble-desktop

    # Install colcon
    apt-get install -y python3-colcon-common-extensions

    print_success "ROS2 Humble installed"
}

install_nodejs() {
    print_header "Installing Node.js"

    # Check if Node.js already installed
    if command -v node &> /dev/null; then
        NODE_VERSION=$(node --version)
        print_warning "Node.js $NODE_VERSION already installed, skipping..."
        return
    fi

    # Install Node.js 18.x LTS
    echo "Adding Node.js repository..."
    curl -fsSL https://deb.nodesource.com/setup_18.x | bash -

    echo "Installing Node.js..."
    apt-get install -y nodejs

    print_success "Node.js installed: $(node --version)"
}

install_mcap() {
    print_header "Installing MCAP Tools"

    # Check if helper_files submodule exists
    if [ ! -f "$APP_DIR/helper_files/install_mcap.sh" ]; then
        print_error "helper_files submodule not found at $APP_DIR/helper_files/"
        print_warning "Initializing git submodules..."
        cd "$APP_DIR"
        git submodule update --init --recursive
    fi

    # Run helper_files mcap installer
    echo "Running mcap installer from helper_files..."
    cd "$APP_DIR"
    bash helper_files/install_mcap.sh

    if [ $? -eq 0 ]; then
        print_success "MCAP tools installed"
    else
        print_error "MCAP installation failed"
        exit 1
    fi
}

install_analyzrb() {
    print_header "Installing analyzeRB"

    # Check if helper_files submodule exists
    if [ ! -f "$APP_DIR/helper_files/analyzeRosBag/install_analyzeRB.sh" ]; then
        print_error "helper_files submodule not found at $APP_DIR/helper_files/"
        print_warning "Initializing git submodules..."
        cd "$APP_DIR"
        git submodule update --init --recursive
    fi

    # Run helper_files analyzeRB installer
    echo "Running analyzeRB installer from helper_files..."
    cd "$APP_DIR/helper_files/analyzeRosBag"
    bash install_analyzeRB.sh

    if [ $? -eq 0 ]; then
        print_success "analyzeRB installed"
    else
        print_error "analyzeRB installation failed"
        exit 1
    fi
}

###############################################################################
# SSH Key Setup
###############################################################################

setup_ssh_keys() {
    print_header "Setting up SSH Keys for GitLab"

    echo "This application needs access to the turtle_interfaces repository on GitLab."
    echo ""
    echo "You have two options:"
    echo "  1. Use an existing SSH private key"
    echo "  2. Generate a new SSH key pair"
    echo ""

    read -p "Do you have an existing SSH key for GitLab? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        # Use existing key
        read -p "Enter path to SSH private key: " SSH_KEY_PATH

        if [ ! -f "$SSH_KEY_PATH" ]; then
            print_error "SSH key not found at $SSH_KEY_PATH"
            exit 1
        fi

        # Copy key to root's SSH directory
        mkdir -p /root/.ssh
        cp "$SSH_KEY_PATH" /root/.ssh/gitlab_key
        chmod 600 /root/.ssh/gitlab_key

        # Add to SSH config
        cat > /root/.ssh/config << EOF
Host gitlab.com
    HostName gitlab.com
    IdentityFile /root/.ssh/gitlab_key
    StrictHostKeyChecking no
EOF

        print_success "SSH key configured"
    else
        # Generate new key
        print_warning "Generating new SSH key..."
        mkdir -p /root/.ssh
        ssh-keygen -t ed25519 -C "rosbag-manager@server" -f /root/.ssh/gitlab_key -N ""

        echo ""
        echo "======================================================================"
        echo "PUBLIC KEY (add this to GitLab):"
        echo "======================================================================"
        cat /root/.ssh/gitlab_key.pub
        echo "======================================================================"
        echo ""
        echo "Steps to add this key to GitLab:"
        echo "  1. Go to https://gitlab.com/-/profile/keys"
        echo "  2. Paste the public key above"
        echo "  3. Give it a title (e.g., 'Rosbag Manager Server')"
        echo "  4. Click 'Add key'"
        echo ""
        read -p "Press Enter after you've added the key to GitLab..."

        # Add to SSH config
        cat > /root/.ssh/config << EOF
Host gitlab.com
    HostName gitlab.com
    IdentityFile /root/.ssh/gitlab_key
    StrictHostKeyChecking no
EOF

        print_success "SSH key configured"
    fi

    # Test SSH connection
    echo "Testing GitLab connection..."
    if ssh -T git@gitlab.com 2>&1 | grep -q "Welcome to GitLab"; then
        print_success "GitLab SSH connection successful"
    else
        print_warning "Could not verify GitLab connection. Continuing anyway..."
    fi
}

###############################################################################
# Application Setup
###############################################################################

clone_application() {
    print_header "Setting up Application"

    # Create application directory
    mkdir -p "$APP_DIR"

    # Check if we're already in the application directory
    if [ "$(pwd)" = "/home/iason/workbench/serverRosbag" ] || [ "$(pwd)" = "$APP_DIR" ]; then
        print_warning "Running from application directory, copying files..."

        # Copy current directory to APP_DIR if not already there
        if [ "$(pwd)" != "$APP_DIR" ]; then
            cp -r "$(pwd)"/* "$APP_DIR/"
        fi
    else
        # Clone from repository (if you have one)
        print_warning "Not in application directory"
        print_warning "Please copy the application files to $APP_DIR manually"
        exit 1
    fi

    cd "$APP_DIR"

    # Initialize git submodules
    echo "Initializing git submodules..."
    git submodule update --init --recursive

    print_success "Application files ready"
}

build_ros2_workspace() {
    print_header "Building ROS2 Workspace"

    cd "$APP_DIR/ros2_ws"

    # Source ROS2
    source /opt/ros/humble/setup.bash

    # Build workspace
    echo "Building workspace with colcon..."
    colcon build

    print_success "ROS2 workspace built"
}

setup_backend() {
    print_header "Setting up Backend"

    cd "$APP_DIR/backend"

    # Create virtual environment
    echo "Creating Python virtual environment..."
    python3 -m venv venv

    # Install dependencies
    echo "Installing Python dependencies..."
    source venv/bin/activate
    pip install --upgrade pip
    pip install -r requirements.txt

    # Create rosbags storage directory
    mkdir -p rosbags

    # Initialize database
    echo "Initializing database..."
    python3 -c "import asyncio; from database import init_database; asyncio.run(init_database())"

    print_success "Backend setup complete"
}

setup_frontend() {
    print_header "Setting up Frontend"

    cd "$APP_DIR/frontend"

    # Install dependencies
    echo "Installing Node.js dependencies..."
    npm install

    # Build production frontend
    echo "Building production frontend..."
    npm run build

    print_success "Frontend setup complete"
}

###############################################################################
# Service Configuration
###############################################################################

setup_systemd_service() {
    print_header "Configuring Systemd Service"

    # Create systemd service file
    cat > /etc/systemd/system/rosbag-manager.service << EOF
[Unit]
Description=ROS2 Rosbag Manager Backend
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$APP_DIR/backend
Environment="PATH=$APP_DIR/backend/venv/bin:/opt/ros/humble/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ExecStartPre=/bin/bash -c 'source /opt/ros/humble/setup.bash && source $APP_DIR/ros2_ws/install/setup.bash'
ExecStart=$APP_DIR/backend/venv/bin/python3 main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

    # Reload systemd
    systemctl daemon-reload

    # Enable service
    systemctl enable rosbag-manager.service

    print_success "Systemd service configured"
}

setup_nginx() {
    print_header "Setting up Nginx (Optional)"

    read -p "Do you want to setup Nginx as a reverse proxy? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        print_warning "Skipping Nginx setup"
        return
    fi

    # Install Nginx
    apt-get install -y nginx

    # Create Nginx config
    cat > /etc/nginx/sites-available/rosbag-manager << EOF
server {
    listen 80;
    server_name _;

    # Frontend
    location / {
        root $APP_DIR/frontend/dist;
        try_files \$uri \$uri/ /index.html;
    }

    # Backend API
    location /api {
        proxy_pass http://127.0.0.1:$BACKEND_PORT;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host \$host;
        proxy_cache_bypass \$http_upgrade;
        client_max_body_size 1000M;
    }
}
EOF

    # Enable site
    ln -sf /etc/nginx/sites-available/rosbag-manager /etc/nginx/sites-enabled/
    rm -f /etc/nginx/sites-enabled/default

    # Test config
    nginx -t

    # Restart Nginx
    systemctl restart nginx
    systemctl enable nginx

    print_success "Nginx configured"
}

###############################################################################
# Finalization
###############################################################################

start_services() {
    print_header "Starting Services"

    # Start backend service
    systemctl start rosbag-manager.service

    # Check status
    sleep 2
    if systemctl is-active --quiet rosbag-manager.service; then
        print_success "Backend service started successfully"
    else
        print_error "Backend service failed to start"
        systemctl status rosbag-manager.service
        exit 1
    fi
}

print_completion_message() {
    print_header "Installation Complete!"

    echo ""
    echo "Rosbag Manager has been successfully installed!"
    echo ""
    echo "Configuration:"
    echo "  - Application directory: $APP_DIR"
    echo "  - Backend running on: http://localhost:$BACKEND_PORT"
    echo "  - Frontend built in: $APP_DIR/frontend/dist"
    echo ""
    echo "Useful commands:"
    echo "  - Check backend status: systemctl status rosbag-manager"
    echo "  - View backend logs: journalctl -u rosbag-manager -f"
    echo "  - Restart backend: systemctl restart rosbag-manager"
    echo "  - Stop backend: systemctl stop rosbag-manager"
    echo ""
    echo "Access the application:"
    if systemctl is-active --quiet nginx; then
        echo "  - Web UI: http://$(hostname -I | awk '{print $1}')"
        echo "  - API docs: http://$(hostname -I | awk '{print $1}')/api/docs"
    else
        echo "  - Backend API: http://localhost:$BACKEND_PORT"
        echo "  - API docs: http://localhost:$BACKEND_PORT/docs"
        echo "  - Frontend: You'll need to serve $APP_DIR/frontend/dist manually"
    fi
    echo ""
}

###############################################################################
# Main Execution
###############################################################################

main() {
    print_header "ROS2 Rosbag Manager - Server Setup"
    echo ""
    echo "This script will install and configure the Rosbag Manager on this server."
    echo "It will install: ROS2 Humble, Node.js, dependencies, and configure services."
    echo ""
    read -p "Continue? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 0
    fi

    check_root
    check_ubuntu_version

    install_system_dependencies
    install_ros2
    install_nodejs
    install_mcap
    install_analyzrb
    setup_ssh_keys
    clone_application
    build_ros2_workspace
    setup_backend
    setup_frontend
    setup_systemd_service
    setup_nginx
    start_services
    print_completion_message

    print_success "Setup complete!"
}

# Run main function
main
