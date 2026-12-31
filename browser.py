import socket
import ssl
import cache

ENTITIES = {"&lt;": "<", "&gt;": ">"}
SOCKETS = {}

MAX_REDIRECT_COUNT = 10


class RedirectError(Exception):
    pass


class URL:
    def __init__(self, url):
        self.view_source = False
        if url.startswith("view-source:"):
            self.view_source = True
            url = url.split(":", 1)[1]

        if url.startswith("data:"):
            self.scheme, url = url.split(":", 1)
            self.media_type, self.data = url.split(",", 1)
            return

        self.scheme, url = url.split("://", 1)
        assert self.scheme in ["http", "https", "file"]

        if self.scheme == "file":
            self.path = url
            return

        if "/" not in url:
            url = url + "/"
        self.host, url = url.split("/", 1)
        self.path = "/" + url

        if self.scheme == "http":
            self.port = 80
        elif self.scheme == "https":
            self.port = 443

        if ":" in self.host:
            self.host, port = self.host.split(":", 1)
            self.port = int(port)

    def make_default_header(self, method="GET", path=None, proto_version="1.0"):
        if path is None:
            path = self.path
        proto_str = (
            f"HTTP/{proto_version}" if self.scheme in ["http", "https"] else self.scheme
        )
        return f"{method.upper()} {path} {proto_str}\r\n\r\n"

    def request(self):
        if self.scheme == "data":
            return self.inline_data()

        if self.scheme == "file":
            with open(self.path, "r", encoding="utf-8") as f:
                return f.read()

        url = self

        for redirect_count in range(MAX_REDIRECT_COUNT + 1):
            # TODO: check cache hit / miss
            is_cached = None

            if is_cached:
                # TODO: get the cache and return it
                # return cache
                pass

            version, status, explanation, response_headers, content = url.request_once()

            # Cache Control
            cache_content = response_headers.get("cache-content", None)
            if cache_content is not None:
                for attr in cache_content.split(","):
                    k = attr
                    if "=" in attr:
                        k, v = attr.split("=")

                    if k != "max-age":
                        # skip the attr other than max-age
                        continue

                    # TODO: Store Cache setting max-age as v

            if status.startswith("3") and "location" in response_headers:
                if redirect_count >= MAX_REDIRECT_COUNT:
                    raise RedirectError("Too many redirects")

                location = response_headers["location"]

                if location.startswith("/"):
                    location = f"{url.scheme}://{url.host}:{url.port}{location}"

                url = URL(location)
                continue

            return content.decode("utf-8")

    def request_once(self):
        key = (self.scheme, self.host, self.port)
        s = SOCKETS.get(key, None)

        if s is None:
            s = socket.socket(
                family=socket.AF_INET,
                type=socket.SOCK_STREAM,
                proto=socket.IPPROTO_TCP,
            )
            s.connect((self.host, self.port))

            if self.scheme == "https":
                ctx = ssl.create_default_context()
                s = ctx.wrap_socket(s, server_hostname=self.host)

            SOCKETS[key] = s

        request = self.make_default_header("GET", self.path, "1.1")
        request = append_header(request, "Host", self.host)
        request = append_header(request, "User-Agent", "Cilk")
        request = append_header(request, "Connection", "keep-alive")

        s.sendall(request.encode("utf-8"))

        with s.makefile("rb") as response:
            statusline = response.readline().decode("utf-8")
            version, status, explanation = statusline.split(" ", 2)

            response_headers = {}

            while True:
                line = response.readline()

                if line in (b"\r\n", b"\n", b""):
                    break

                header, value = line.decode("utf-8").split(":", 1)
                response_headers[header.casefold()] = value.strip()

            assert "transfer-encoding" not in response_headers
            assert "content-encoding" not in response_headers

            content_len = int(response_headers["content-length"])
            content = response.read(content_len)

            if len(content) != content_len:
                raise EOFError("Incomplete response body")

        return version, status, explanation, response_headers, content

    def inline_data(self):
        return self.data


def append_header(request, key, value):
    new_line = f"{key}: {value}\r\n"
    request = request[:-2] + new_line + "\r\n"
    return request


def show(body):
    in_tag = False
    in_entity = False
    word = ""

    for c in body:
        if in_entity:
            candidate = word + c

            if candidate in ENTITIES:
                print(ENTITIES[candidate], end="")
                word = ""
                in_entity = False
                continue

            elif any(key.startswith(candidate) for key in ENTITIES):
                word = candidate
                continue

            else:
                print(word, end="")
                word = ""
                in_entity = False

        if c == "<":
            in_tag = True

        elif c == ">":
            in_tag = False

        elif not in_tag:
            if c == "&":
                word = c
                in_entity = True
            else:
                print(c, end="")

    if in_entity:
        print(word, end="")


def show_raw_response(body):
    print(body)


def load(url):
    body = url.request()

    if url.view_source:
        show_raw_response(body)
    else:
        show(body)


if __name__ == "__main__":
    import sys

    load(URL(sys.argv[1]))
