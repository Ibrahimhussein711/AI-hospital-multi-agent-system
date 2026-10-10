sudo apt update
sudo apt install python3-venv python3-full -y

python3 -m venv .venv

source .venv/bin/activate

python -m pip install -r requirements.txt