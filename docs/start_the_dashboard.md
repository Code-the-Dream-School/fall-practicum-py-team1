
### Section No 1 ###


# ***1. How to Start the Dashboard (Detailed Instructions)***

This section explains how to start the Air Pollution Dashboard whenever you want to use it.including how to keep it running when your laptop is turned off.

The dashboard is hosted on an AWS EC2 Ubuntu server and managed by a Linux service called systemd.
Once the EC2 instance starts, systemd automatically starts the Streamlit dashboard in the background. You do not need to manually run the Streamlit command every time.

There are two environments involved:

- Local computer (Windows): Used to connect to AWS EC2 using your `.pem` SSH key.
- AWS EC2 Ubuntu server: Contains the project files, Python virtual environment, dependencies, and dashboard.

All Linux, Python, and systemd commands must be executed inside the EC2 Ubuntu terminal.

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

- Important: Do not stop or terminate the EC2 instance while you want the dashboard to remain accessible.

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

**Important:** Do not run the following commands inside your project's VS Code terminal or the AWS browser console. These connection commands are executed on your local Windows computer. SSH connection commands are executed on your local Windows computer. Linux and systemd commands are executed after connecting to Ubuntu.

### ***Part C: Navigate to the Downloads Folder***

Your PEM key was downloaded to your Windows Downloads folder by default.

In PowerShell, execute:

```powershell
cd "$HOME\Downloads"
```

To check whether your PEM file is present, 

In PowerShell, execute:

```powershell
dir *.pem
```

You should see:

`city-air-tracker-streamlit-dashboard-key.pem`

If you do not see the file, locate where you saved it and navigate to that folder instead.

### ***Part D: Find the Current Public IP Address***

Our EC2 instance uses an automatically assigned public IPv4 address.
The public IP address may change when the instance is stopped and started again.

To find the latest IP:

-  Open AWS EC2.
-  Navigate to Instances → Instances.
-  Select City-air-tracker-streamlit-dashboard.
-  Locate the Public IPv4 address field.
-  Copy the current IP address.

-  Important: Always use the latest public IP address after restarting the instance.

### *** Part E: Connect to the EC2 Ubuntu Server ***

Since PowerShell is already open in your Downloads folder, execute:
In PowerShell, execute:

```powershell
ssh -i "city-air-tracker-streamlit-dashboard-key.pem" ubuntu@YOUR_CURRENT_PUBLIC_IP
```

For example:

- ssh -i "city-air-tracker-streamlit-dashboard-key.pem" ubuntu@3.139.234.129

If your downloaded PEM file has a different name, use its actual filename.

If you see this message on your first connection:
Are you sure you want to continue connecting (yes/no/[fingerprint])? 
Verify the server fingerprint and type: "yes".
If successful, you will see something like:

- Last login: Sun Dec 13 19:29:58 2026
- ubuntu@ip-172-31-0-193:~$


### *** Step 3: Check the Streamlit Dashboard Service ***

 The dashboard is now managed by systemd.
 We previously created the service configuration: `/etc/systemd/system/streamlit-dashboard.service`

 The service is configured to:

    Start Streamlit automatically when the EC2 instance boots.
    Run Streamlit in the background.
    Restart Streamlit automatically if the application crashes.
    Continue running even after the SSH connection is closed.
    Start automatically after an EC2 reboot.

To check the service status, execute:
 ` sudo systemctl status streamlit-dashboard `

 Expected output:
    
    `● streamlit-dashboard.service - Streamlit Dashboard `
    ` Loaded: loaded (/etc/systemd/system/streamlit-dashboard.service; enabled) `
    ` Active: active (running) `

Expected result: The service should show:

Active: active (running)

If the service is already running, no additional startup command is necessary.
If the Service Is Not Running

If the status shows inactive or failed, execute:
 ` sudo systemctl start streamlit-dashboard `

Then verify again:
` sudo systemctl status streamlit-dashboard `

If it fails again, inspect the logs:
` sudo journalctl -u streamlit-dashboard -n 80 --no-pager ` 

Do not manually run another Streamlit instance because the systemd service already manages the application.

### *** Step 4: Check Swap Memory ***

Our EC2 instance has a configured 2 GB swap file to help reduce the risk of memory exhaustion.

After starting or restarting the EC2 instance, check memory:
` free -h `

Check whether swap is active:
` swapon --show `

If swap is already active, no additional action is required.

If swap is not active, execute:
` sudo swapon /swapfile `

Check again:
` free -h `

Expected output should show approximately:
text

               total        used        free      shared  buff/cache   available
Mem:           909Mi       314Mi       399Mi       2.7Mi       306Mi       595Mi
Swap:          2.0Gi          0B       2.0Gi

Note: Swap is supplementary memory, not a replacement for sufficient physical RAM.

### *** Step 5: Open the Streamlit Dashboard ***

Once the systemd service shows active (running), open your browser.

Use the current EC2 public IP address: http://YOUR_CURRENT_PUBLIC_IP:8501

For example:

http://3.139.234.129:8501

The dashboard should now be accessible.

### *** Step 6: Disconnect SSH and Turn Off Your Laptop ***

Once you have confirmed that the dashboard is working:

Return to your Ubuntu SSH terminal.
Execute:    
` exit `
Your SSH connection will close.
Close PowerShell.
You can now shut down your Windows laptop.

Important: Disconnecting SSH or shutting down your laptop will not stop the dashboard.
The dashboard continues running independently on your AWS EC2 instance.


### *** Step 7: Verify the Dashboard Is Still Online ***

After disconnecting from SSH:

    Open your dashboard URL in your browser.
    Confirm that the dashboard is still accessible.

The EC2 instance must remain in the Running state.

Do not select Stop instance or Terminate instance if you want the dashboard to stay online.


### Section No 2 ###

### *** Step 1:  How to Stop the Dashboard ***

If you want to temporarily stop the Streamlit dashboard without stopping your EC2 instance, connect to Ubuntu and execute:
` sudo systemctl stop streamlit-dashboard `

To start it again:
` sudo systemctl restart streamlit-dashboard `

To check its current status:
` sudo systemctl status streamlit-dashboard ` 


### Section No 3 ###

### *** Important Dashboard Management Commands ***

- Task	                                            Command
- Check dashboard status                  	` sudo systemctl status streamlit-dashboard `
- Start dashboard	                        ` sudo systemctl start streamlit-dashboard `
- Stop dashboard                          	` sudo systemctl stop streamlit-dashboard `
- Restart dashboard                       	` sudo systemctl restart streamlit-dashboard `
- View live dashboard logs                	` sudo journalctl -u streamlit-dashboard -f `
- View recent dashboard logs              	` sudo journalctl -u streamlit-dashboard -n 80 --no-pager `
- Enable automatic startup	                ` sudo systemctl enable streamlit-dashboard `
- Disable automatic startup               	` sudo systemctl disable streamlit-dashboard `


### Section No 4 ### 

### *** Important Notes ***

    Laptop can be turned off: The dashboard runs on AWS EC2, not on your local computer.
    SSH can be disconnected: The systemd service continues running after you execute exit.
    EC2 must remain running: Stopping the EC2 instance makes the dashboard unavailable.
    Public IP can change: Check the current Public IPv4 address after restarting a stopped instance.
    Automatic startup: The systemd service starts Streamlit automatically whenever the EC2 instance boots.
    Automatic restart: If Streamlit crashes, systemd attempts to restart it.
    AWS costs: EC2 compute charges generally stop while an instance is stopped, but associated storage and some other resources may still incur charges.
    Network access: The EC2 Security Group must allow inbound TCP traffic on port 8501. For security, restrict access to trusted IP addresses and use HTTPS and authentication for production access.

Final workflow: Start EC2 → Copy current Public IP → Connect using SSH → Check systemd service → Open dashboard → Disconnect SSH → Turn off laptop.

Your dashboard will remain online as long as the EC2 instance is running and the application and its dependencies are healthy.

