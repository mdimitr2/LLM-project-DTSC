# modal_app.py
import os
from modal import App, Image, Secret, web_server

app = App("llm-streamlit-app")

image = (
    Image.debian_slim()
    .pip_install(
        "streamlit==1.38.0",
        "pandas==2.2.2",
        "supabase==2.6.0",
        "python-dotenv==1.0.1",
    )
    # If app_streamlit.py is NOT at repo root, change the *left* path below.
    # Example if it's under a folder: "llm-pipeline/app_streamlit.py"
    .add_local_file("app_streamlit.py", "/root/app/app_streamlit.py", copy=True)
)

@app.function(image=image, secrets=[Secret.from_name("supabase-secrets")])
@web_server(port=8000)
def serve():
    import subprocess, sys
    os.chdir("/root/app")
    cmd = [
        sys.executable, "-m", "streamlit", "run", "app_streamlit.py",
        "--server.port", "8000",
        "--server.address", "0.0.0.0",
        "--server.headless", "true",
        "--browser.gatherUsageStats", "false",
    ]
    # Block so Modal proxies the Streamlit server to your .modal.run URL
    subprocess.run(cmd, check=True)
