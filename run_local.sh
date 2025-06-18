#!/bin/bash
# Lokální spuštění DWH Assistant pro testování

cd /home/ubuntu/develop/dwh-assistant

# Aktivace venv
#source myenv/bin/activate

# Načtení lokálního .env
export $(cat .env.local | grep -v '^#' | xargs)

# Spuštění na portu 8091 pro lokální testování
python -c "
import uvicorn
from gateway import app

if __name__ == '__main__':
    uvicorn.run(
        app,
        host='0.0.0.0',
        port=8091,
        reload=False,
        log_level='info'
    )
"
