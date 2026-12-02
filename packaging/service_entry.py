"""Console-capable service entry; Electron launches it without a console window."""
from backend.service import main

if __name__=='__main__':
    raise SystemExit(main())
