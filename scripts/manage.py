import argparse
import getpass
import ipaddress
import json
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def configure():
    path = ROOT / ".env"
    template = (ROOT / ".env.example").read_text(encoding="utf-8").replace("FB_SECRET=\n", "FB_SECRET=" + secrets.token_urlsafe(48) + "\n", 1)
    try:
        with path.open("x",encoding="utf-8") as file:
            file.write(template)
    except FileExistsError:
        pass

def parser():
    cli = argparse.ArgumentParser(description="Food Bridge local operator")
    commands = cli.add_subparsers(dest="command",required=True)
    for name in ("configure","init","demo","demo-accounts","demo-showcase","admin","serve","recovery","restore"):
        command = commands.add_parser(name)
        if name == "demo-accounts":
            command.add_argument("--json",action="store_true")
            command.add_argument("--hosted", action="store_true", help="derive hosted demo sign-ins from a private key prompt")
        if name == "demo-showcase":
            command.add_argument("donor_email")
            command.add_argument("ngo_email")
            command.add_argument("--volunteer-login",action="store_true",help="show the fictional volunteer credentials in a private terminal")
        if name == "serve":
            command.add_argument("--demo",action="store_true")
            command.add_argument("--lan",metavar="PRIVATE_IP")
            command.add_argument("--port",type=int,default=8000)
        if name == "admin":
            command.add_argument("email")
            command.add_argument("--name",default="Food Bridge Administrator")
        if name == "recovery":
            command.add_argument("email")
            command.add_argument("--demo",action="store_true")
            command.add_argument("--port",type=int,help="use the current local server port in the link")
        if name == "restore":
            command.add_argument("name")
            command.add_argument("--demo",action="store_true")
    return cli


def print_demo_accounts(accounts, as_json):
    if as_json:
        print(json.dumps(accounts))
    else:
        for role, entry in accounts.items():
            print(f"{role.title():12} {entry['email']:28} {entry['password']}")


def main():
    cli=parser()
    args=cli.parse_args()
    if args.command == "demo-accounts" and args.hosted:
        from database.seeds.demo import credentials

        key = getpass.getpass("Hosted demo access key: ")
        if len(key) < 32:
            cli.error("Enter the hosted FB_DEMO_ACCESS_KEY of at least 32 characters.")
        print_demo_accounts(credentials(key), args.json)
        return
    configure()
    if args.command == "configure":
        return
    if args.command in {"demo", "demo-accounts", "demo-showcase"} or getattr(args,"demo",False):
        os.environ["FB_DEMO"]="1"
    bind = "127.0.0.1"
    if args.command == "serve":
        if args.lan:
            try:
                address = ipaddress.ip_address(args.lan)
                if address.version != 4 or not any(address in ipaddress.ip_network(net)
                    for net in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
                    raise ValueError()
            except ValueError:
                cli.error("Enter a private IPv4 address assigned to this computer, or 10.0.2.2 for the emulator.")
            bind = "127.0.0.1" if args.lan == "10.0.2.2" else args.lan
            os.environ["FB_PUBLIC_URL"] = f"http://{args.lan}:{args.port}"
            os.environ["FB_COOKIE_SECURE"] = "0"
        elif args.port != 8000:
            os.environ["FB_PUBLIC_URL"] = f"http://127.0.0.1:{args.port}"
    elif args.command == "recovery" and args.port is not None:
        if not 1 <= args.port <= 65535:
            cli.error("Enter a port between 1 and 65535.")
        os.environ["FB_PUBLIC_URL"] = f"http://127.0.0.1:{args.port}"
        os.environ["FB_COOKIE_SECURE"] = "0"
    from backend.config import check_configuration
    from backend.database import SessionLocal, begin_write
    from database.migrations import migrate
    if args.command == "demo-showcase":
        from database.seeds.showcase import require_demo_database, seed_showcase
        try:
            require_demo_database()
            check_configuration()
            migrate()
            result = seed_showcase(args.donor_email, args.ngo_email, show_volunteer_login=args.volunteer_login)
        except ValueError as error:
            cli.error(str(error))
        print(json.dumps(result, indent=2))
        return
    check_configuration()
    if args.command == "restore":
        from backend.services.backups import restore
        from backend.security.auth import audit
        restore(args.name)
        with SessionLocal() as db:
            begin_write(db)
            audit(db, None, "database_restored", args.name)
            db.commit()
        print("Backup restored. Sessions were revoked.")
        return
    migrate()
    if args.command in {"demo","demo-accounts","serve"} and (args.command in {"demo","demo-accounts"} or args.demo):
        from database.seeds.demo import credentials, seed
        seed()
        if args.command == "demo-accounts":
            print_demo_accounts(credentials(), args.json)
            return
        print("Use python -m scripts.manage demo-accounts in a private terminal for demo sign-ins.", flush=True)
    if args.command == "serve":
        import uvicorn
        uvicorn.run("backend.main:app",host=bind,port=args.port,proxy_headers=False,access_log=False)
    elif args.command in {"admin","recovery"}:
        from sqlalchemy import select
        from backend.models import User
        from backend.routers.auth import make_reset, user_email
        from backend.schemas import EMAIL
        from backend.security.auth import audit, hasher
        email=args.email.strip().casefold()
        if not EMAIL.fullmatch(email) or len(email)>254:
            cli.error("Enter a valid email.")
        with SessionLocal() as db:
            begin_write(db)
            if args.command=="admin":
                if db.scalar(select(User.id).where(User.email==email)):
                    cli.error("Email already exists.")
                first=getpass.getpass("New administrator password: ")
                second=getpass.getpass("Confirm administrator password: ")
                if not 12<=len(first)<=128 or first!=first.strip() or first!=second:
                    cli.error("Passwords must match and contain 12 to 128 characters with no surrounding spaces.")
                user=User(name=args.name,email=email,password=hasher.hash(first),role="admin")
                db.add(user)
                db.flush()
                audit(db,user,"local_admin_created",user.id)
                db.commit()
                print("Administrator created.")
            else:
                user=user_email(db,email)
                if not user or not user.active:
                    cli.error("Account is unavailable.")
                link=make_reset(db,user)
                db.commit()
                print("Private one-time link. Give it only to the account owner after verifying their identity.")
                print(link)
    else:
        print("Food Bridge database initialized.")

if __name__ == "__main__":
    main()
