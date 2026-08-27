import json
from http.server import BaseHTTPRequestHandler

EXAMPLES = [
    {
        "id": "hello_world",
        "title": "01. Hello World",
        "code": """-- Hello World in Akasha
cheppu("Namaste, Akasha!")
cheppu("Welcome to the Telugu-inspired programming language.")
"""
    },
    {
        "id": "variables",
        "title": "02. Variables & Arithmetic",
        "code": """-- Variables (viluva) and Constants (sthiram)
viluva peru = "Subhash"
viluva vayasu = 22
sthiram PI = 3.14159

cheppu(f"Peru: {peru}, Vayasu: {vayasu}")

viluva a = 20
viluva b = 6
cheppu(f"a + b = {a + b}")
cheppu(f"a * b = {a * b}")
cheppu(f"a / b = {a / b}")
"""
    },
    {
        "id": "conditionals",
        "title": "03. Conditionals (okavela)",
        "code": """-- Conditional Branching
viluva marks = 85

okavela marks >= 90 {
    cheppu("Grade: A+ (Uttamam)")
} mariyu marks >= 80 {
    cheppu("Grade: A (Baga undi)")
} lekapothe {
    cheppu("Grade: Needs improvement")
}
"""
    },
    {
        "id": "functions",
        "title": "04. Recursive Fibonacci",
        "code": """-- Recursive Fibonacci in Akasha
karyam fib(n: Sankhya): Sankhya {
    okavela n <= 1 { phalitham n }
    phalitham fib(n - 1) + fib(n - 2)
}

cheppu("Fibonacci sequence (0..8):")
prathi i lo 0..9 {
    cheppu(f"  fib({i}) = {fib(i)}")
}
"""
    },
    {
        "id": "bubble_sort",
        "title": "05. Bubble Sort Algorithm",
        "code": """-- Bubble Sort Algorithm in Akasha
karyam bubble_sort(arr) {
    viluva n = parimaanam(arr)
    prathi i lo 0..n {
        prathi j lo 0..(n - i - 1) {
            okavela arr[j] > arr[j + 1] {
                viluva temp = arr[j]
                arr[j] = arr[j + 1]
                arr[j + 1] = temp
            }
        }
    }
    phalitham arr
}

viluva list_data = [64, 34, 25, 12, 22, 11, 90]
cheppu(f"Before: {list_data}")
viluva sorted_data = bubble_sort(list_data)
cheppu(f"After:  {sorted_data}")
"""
    }
]


class handler(BaseHTTPRequestHandler):
    def _set_headers(self, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_OPTIONS(self) -> None:
        self._set_headers(200)

    def do_GET(self) -> None:
        self._set_headers(200)
        self.wfile.write(json.dumps({"examples": EXAMPLES}, ensure_ascii=False).encode("utf-8"))
