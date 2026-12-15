
# ***1. How to Start the Dashboard (Detailed Instructions)***

This section explains how to start the Air Pollution Dashboard whenever you want to use it.

There are two environments involved:

- Local computer (Windows): Used to connect to AWS EC2 using your `.pem` SSH key.
- AWS EC2 Ubuntu server: Contains the project files, Python virtual environment, dependencies, and dashboard.

All Python and Streamlit commands must be executed inside the EC2 Ubuntu terminal.

## ***Step 1: Open AWS EC2 in Your Browser***

- Open your browser.
- Visit https://console.aws.amazon.com/ec2/
- Sign in to your AWS account.
- Select EC2 from the AWS Console.
- From the left navigation menu, click Instances → Instances.
- Find your EC2 instance.

Check that the instance state is Running.

If the instance is stopped:

- Select the instance.
- Click Instance state.
- Select Start instance.
- Wait until its state becomes Running.

## ***Step 2: Download Your PEM Key and Connect to Your EC2 Ubuntu Server***

Your PEM key is required to securely connect your Windows computer to your AWS EC2 Ubuntu server.

### ***Part A: Create and Download the PEM Key (First-Time Setup Only)***

If you are creating a new EC2 instance, you must create a key pair before launching it.

- Open the AWS Management Console.
- Navigate to EC2 → Network & Security → Key Pairs.
- Click Create key pair.
- Enter the key pair name:

`city-air-tracker-streamlit-dashboard-key`

Select the following settings:

- Click Create key pair.
- AWS will automatically download the `.pem` file to your computer.

**Important:** AWS allows you to download the private key only once when creating the key pair. Keep it somewhere safe.

**For the existing EC2 instance:**

The key pair assigned to the instance must match the key pair shown in its EC2 instance details.

Look in your Windows Downloads folder for the corresponding PEM file.

The key pair currently assigned to our instance is: `city-air-tracker-streamlit-dashboard-key`

If you already downloaded the original PEM file, look in your Windows Downloads folder for:

`city-air-tracker-streamlit-dashboard-key.pem`

If you lost the PEM file, AWS does not allow you to download the original private key again. You will need an alternative recovery method or configure new SSH access.

Keep your PEM file private. Never upload it to GitHub or share it with anyone.

### ***Part B: Open Windows PowerShell***

You will use PowerShell on your local Windows computer to connect to AWS. (This documentation is written in Windows; Mac commands may change.)

- Press the Windows key.
- Search for PowerShell.
- Open Windows PowerShell.

You should see a terminal window similar to:

```powershell
PS C:\Users\YourUsername>
```

**Important:** Do not run the following commands inside your project's VS Code terminal or the AWS browser console. These connection commands are executed on your local Windows computer.

### ***Part C: Navigate to the Downloads Folder***

Your PEM key was downloaded to your Windows Downloads folder by default.

In PowerShell, execute:

```powershell
cd "$HOME\Downloads"
```

To check whether your PEM file is present, execute:

```powershell
dir *.pem
```

You should see:

`city-air-tracker-streamlit-dashboard-key.pem`

If you do not see the file, locate where you saved it and navigate to that folder instead.

### ***Part D: Connect to the EC2 Ubuntu Server***

| Setting | Select |
|---|---|
| Connection method | EC2 Instance Connect |
| Network | Public subnet access |
| Public IP | Check the latest address in AWS Console |
| Username | `ubuntu` |
| SSH port | `22` |

**Important: Public IP Address Changes**

Our EC2 instance uses an automatically assigned public IPv4 address.

The public IP address is released when the instance is stopped. When the instance starts again, AWS may assign a different public IP address.

To find the latest IP:

- Open AWS EC2.
- Navigate to Instances → Instances.
- Select City-air-tracker-streamlit-dashboard.
- Locate the Public IPv4 address field.
- Copy the current IP address.

**Connect using Windows PowerShell and PEM Key**

Since PowerShell is already open in your Downloads folder, execute:

```powershell
ssh -i "city-air-tracker-streamlit-dashboard-key.pem" ubuntu@YOUR_CURRENT_PUBLIC_IP
```

For example:

```powershell
ssh -i "city-air-tracker-streamlit-dashboard-key.pem" ubuntu@3.139.234.129
```

If your downloaded PEM file has a different name, use its actual filename.

If you see this message on your first connection:

```text
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

Type:

```text
yes
```

If successful, you will see something like:

```text
Last login: Thu Dec 10 05:05:37 2026 from 172.56.123.155
ubuntu@ip-172-31-0-193:~$
```

You are now connected to your AWS EC2 Ubuntu server.

**Important:** `172.56.123.155` is the private IP coming from AWS when we created the instance. It generates this private IP.

## ***Step 3: Navigate to the Project Root Directory***

After connecting, execute:

```bash
cd ~/fall-practicum-py-team1
```

Expected output:

```bash
ubuntu@ip-172-31-0-193:~$ cd ~/fall-practicum-py-team1
ubuntu@ip-172-31-0-193:~/fall-practicum-py-team1$
```

To verify that you are in the correct directory, execute:

```bash
pwd
```

Expected output:

```text
/home/ubuntu/fall-practicum-py-team1
```

## ***Step 4: Activate the Python Virtual Environment***

The project uses a Python virtual environment named `venv`.

Activating it ensures that the project uses the installed dependencies.

Execute:

```bash
source venv/bin/activate
```

Expected output:

```bash
(venv) ubuntu@ip-172-31-0-193:~/fall-practicum-py-team1$
```

## ***Step 5: Check Swap Memory***

Our EC2 instance has a configured 2 GB swap file to help prevent Streamlit from being terminated because of memory limitations.

Execute:

```bash
free -h
```

If the output shows:

```text
               total        used        free      shared  buff/cache   available
Mem:           909Mi       314Mi       432Mi       2.7Mi       272Mi       594Mi
Swap:             0B          0B          0B
```

**Enable swap memory**

Run this command in your Ubuntu terminal:

```bash
sudo swapon /swapfile
```

Execute again:

```bash
free -h
```

Expected output:

```text
               total        used        free      shared  buff/cache   available
Mem:           909Mi       332Mi       432Mi       2.7Mi       274Mi       586Mi
Swap:          2.0Gi          0B       2.0Gi
```

## ***Step 6: Run the Streamlit Dashboard***

Execute:

```bash
streamlit run services/pipeline/src/pipeline/orchestration/dashboard.py --server.address 0.0.0.0
```

Expected output:

```text
You can now view your Streamlit app in your browser.

  Local URL: http://localhost:8501
  Network URL: http://172.31.0.193:8501
  External URL: http://3.139.234.129:8501
Matching function loaded successfully: True
```

Follow the external link to see the dashboard in your browser.
