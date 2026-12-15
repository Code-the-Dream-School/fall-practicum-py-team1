
# ***Initial AWS EC2 Setup and Dashboard Setup***

This section explains the initial setup performed to deploy the Air Pollution Monitoring Dashboard on AWS EC2.

These steps are generally performed only once when creating and configuring the EC2 instance. Other team members do not need to repeat them if they use the same configured EC2 instance.

## ***Step 1: Create an AWS EC2 Instance***

- Open the AWS Management Console: https://console.aws.amazon.com/ec2/
- Navigate to EC2 → Instances.
- Click Launch Instance.
- Configure the instance with the following settings:

| Setting | Configuration |
|---|---|
| Instance name | `City-air-tracker-streamlit-dashboard` |
| Operating System | `Ubuntu Server 24.04 LTS` |
| Architecture | `64-bit (x86)` |
| Instance type | `t3.micro` |
| Region | `US East (Ohio)` |
| Availability Zone | `us-east-2a` |

- Configure the key pair (explained in Step 2).
- Configure the network settings and security group.
- Configure the storage.
- Click Launch Instance.

Wait until the instance state shows Running and the status checks pass.

**Important:** Ubuntu is installed as the operating system when the EC2 instance is launched using the Ubuntu AMI. You do not need to separately install Ubuntu on your Windows computer.

## ***Step 2: Create and Download the PEM Key***

The PEM key is used to establish a secure SSH connection between your Windows computer and the EC2 Ubuntu server.

- During EC2 instance creation, navigate to Key pair (login).
- Select Create new key pair.
- Enter the key pair name:

`city-air-tracker-streamlit-dashboard-key`

- Select the key pair type and private key file format (RSA and .pem, respectively).
- Click Create key pair.
- AWS automatically downloads the PEM file to your computer.

The downloaded file is:

`city-air-tracker-streamlit-dashboard-key.pem`

**Important:**

- AWS allows you to download the original private key only once.
- Keep the PEM file secure.
- Never upload it to GitHub or share it with other people.
- If the original PEM file is lost, AWS cannot download it again.

## ***Step 3: Configure EC2 Security Group***

The security group controls which network connections are allowed to reach the EC2 instance.

Configure the following inbound rules:

| Type | Port | Source |
|---|---|---|
| SSH | `22` | Your public IP |
| Custom TCP | `8501` | Your public IP |

Port 22 is required for SSH access, while port 8501 is used to access the Streamlit dashboard.

**Security recommendation:** Avoid allowing unrestricted public access (`0.0.0.0/0`) unless absolutely necessary. Restrict access to trusted IP addresses.

## ***Step 4: Connect to the EC2 Ubuntu Server***

Use Windows PowerShell and the downloaded PEM key to connect to the instance.

Navigate to the Downloads folder:

```powershell
cd "$HOME\Downloads"
```

Connect using SSH:

```powershell
ssh -i "city-air-tracker-streamlit-dashboard-key.pem" ubuntu@YOUR_EC2_PUBLIC_IP
```

Replace `YOUR_EC2_PUBLIC_IP` with the public IPv4 address displayed in AWS.

After connecting successfully, you should see an Ubuntu terminal prompt similar to:

```bash
ubuntu@ip-172-31-0-193:~$
```

## ***Step 5: Update Ubuntu and Install Required System Packages***

After connecting to the EC2 Ubuntu server, update the package lists:

```bash
sudo apt update
```

Upgrade installed packages:

```bash
sudo apt upgrade -y
```

Install Python, pip, virtual environment support, Git, and other required system packages:

```bash
sudo apt install -y python3 python3-pip python3-venv git
```

These packages provide the environment needed to run the Python project.

## ***Step 6: Clone the Project Repository***

Navigate to the Ubuntu home directory:

```bash
cd ~
```

Clone the project repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

Replace `YOUR_GITHUB_REPOSITORY_URL` with the actual GitHub repository URL.

Navigate into the project directory:

```bash
cd ~/fall-practicum-py-team1
```

**Note:** If the project files were transferred to EC2 using another method, cloning the repository again is not necessary.

## ***Step 7: Create the Python Virtual Environment***

Create a virtual environment named `venv`:

```bash
python3 -m venv venv
```

Activate the virtual environment:

```bash
source venv/bin/activate
```

After activation, the terminal should show:

```bash
(venv) ubuntu@ip-172-31-0-193:~/fall-practicum-py-team1$
```

The virtual environment isolates the project's Python dependencies from the system-wide Python installation.

## ***Step 8: Install Project Requirements***

Upgrade pip:

```bash
pip install --upgrade pip
```

Install all Python dependencies listed in the project's `requirements.txt` file:

```bash
pip install -r requirements.txt
```

This installs the required Python libraries, such as Streamlit, Pandas, NumPy, Plotly, Supabase, and other dependencies specified in the requirements file.

**Important:** The `requirements.txt` file must be available in the project root directory.

You do not need to reinstall these dependencies every time you restart the EC2 instance.

## ***Step 9: Configure the Environment Variables (.env)***

The dashboard requires Supabase credentials to retrieve data.

Create or transfer the `.env` file into the project root directory:

`~/fall-practicum-py-team1/.env`

Ensure it contains the required environment variables, such as:

```text
SUPABASE_URL=your_supabase_project_url
SUPABASE_KEY=your_supabase_key
```

Use the actual credentials from the Supabase project.

**Important:**

- Never upload `.env` to GitHub.
- Make sure `.env` is included in `.gitignore`.
- Keep the Supabase credentials private.

## ***Step 10: Configure Swap Memory***

The EC2 instance has limited physical RAM. A 2 GB swap file was configured to help reduce application crashes caused by memory pressure.

The initial swap file setup was performed using:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

To verify swap memory:

```bash
free -h
```

The output should show approximately 2 GB under the Swap row.

To make swap activation persistent across server reboots, configure `/etc/fstab` appropriately. Do not add duplicate entries if one already exists.

**Important:** The swap file only needs to be created once. After an EC2 restart, check whether it is active and enable the existing file if necessary:

```bash
sudo swapon /swapfile
```

## ***Step 11: Verify the Initial Setup***

Before using the dashboard, verify that:

- The EC2 instance is running.
- Ubuntu is installed and accessible.
- Python and pip are installed.
- Git is installed.
- The project repository is available.
- The Python virtual environment exists.
- The dependencies from `requirements.txt` are installed.
- The `.env` file contains valid Supabase credentials.
- The swap file is configured.

After completing these steps, the EC2 server is ready to run the Air Pollution Monitoring Dashboard.

**Important:** These are initial deployment and configuration steps. For normal dashboard usage, you do not need to recreate the EC2 instance, reinstall Ubuntu, recreate the virtual environment, or reinstall project dependencies.
