import argparse
import os

import uvicorn
from dotenv import load_dotenv

if __name__ == '__main__':
    load_dotenv()
    parser = argparse.ArgumentParser(description='启动新零售用户画像与精准营销平台')
    parser.add_argument('--host', default=os.getenv('APP_HOST', '127.0.0.1'))
    parser.add_argument('--port', type=int, default=int(os.getenv('APP_PORT', '8000')))
    parser.add_argument('--reload', action='store_true')
    args = parser.parse_args()
    uvicorn.run('main:app', host=args.host, port=args.port, reload=args.reload)
