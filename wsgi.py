from werkzeug.middleware.proxy_fix import ProxyFix
from run import app, ensure_initialized

# Trust Render / cloud reverse-proxy HTTPS and client IP headers
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Ensure instance folder, tables, default staff accounts, and Ward 1 zones exist on startup
ensure_initialized()

if __name__ == "__main__":
    app.run()
