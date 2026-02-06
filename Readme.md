Step 1: Install Python

Go to python.org
 and download Python 3.8+.

During installation, check “Add Python to PATH”.

Open Command Prompt or PowerShell and verify:

python --version

Step 2: Download the Project

Option A: Using Git

git clone https://github.com/yourusername/voice-locked-vault.git
cd voice-locked-vault


Option B: Direct Download

Download the ZIP file from your repository.

Extract it to a folder (e.g., C:\Voice-Locked-Vault).

Open Command Prompt/PowerShell in that folder.

Step 3: Create Virtual Environment

Windows:

python -m venv venv
venv\Scripts\activate


macOS/Linux:

python3 -m venv venv
source venv/bin/activate


You should now see (venv) in your terminal.

Step 4: Install Dependencies

If requirements.txt exists:

pip install --upgrade pip
pip install -r requirements.txt


If not, install manually:

pip install tkinter bcrypt cryptography sounddevice soundfile numpy

Step 5: Configure Email for OTP

Open main.py.

Find email configuration section:

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "your-email@gmail.com"
SENDER_PASSWORD = "your-app-password"  # 16-character Gmail App Password


Generate Gmail App Password:

Go to Google Account Security

Enable 2-Step Verification

Go to App Passwords → select "Mail" → generate a 16-character password

Paste it in SENDER_PASSWORD.

Step 6: Run the Application
python main.py


Click Sign Up → Fill details → Send OTP → Verify OTP.

Record your voice for first-time setup.

Login and access your vault:

Add files → Files encrypted automatically.

Unlock files → Voice verification required.

Exit → Voice verification required.

Step 7: Troubleshooting

Missing module: pip install <module_name>

Microphone not working: Check system permissions.

Voice verification failing: Record in a quiet environment with the same phrase.

OTP not sending: Ensure Gmail App Password is correct and 2-step verification is enabled.