"""
The language reference, in one place. Studio, the online compiler and the README
all read from here, and the tests run every example and compare what it prints.
"""

from __future__ import annotations

VERSION = "0.2.0"

# word, telugu script, what the word means, what it does, example
KEYWORDS: list[tuple[str, str, str, str, str]] = [
    ("viluva", "విలువ", "value", "Makes a variable", 'viluva peru = "Ravi"\ncheppu(peru)'),
    ("sthiram", "స్థిరం", "constant", "Makes a value that cannot change", "sthiram GST = 0.18\ncheppu(GST)"),
    ("rahasyam", "రహస్యం", "secret", "Makes a value that refuses to be printed",
     'rahasyam pin = "4821"\ncheppu(pin == "4821")'),
    ("okavela", "ఒకవేళ", "if", "Runs a block when something is true", 'okavela 5 > 3 { cheppu("yes") }'),
    ("mariyu", "మరియు", "and", "Joins two conditions. After a block it means else-if",
     'viluva n = 7\nokavela n > 9 { cheppu("big") }\nmariyu n > 5 mariyu n < 9 { cheppu("medium") }'),
    ("lekapothe", "లేకపోతే", "otherwise", "Runs when no condition was true",
     'okavela 1 > 3 { cheppu("yes") } lekapothe { cheppu("no") }'),
    ("leda", "లేదా", "or", "True when either side is true", "cheppu(nijam leda abaddham)"),
    ("kaadu", "కాదు", "not", "Turns true into false and false into true", "cheppu(kaadu nijam)"),
    ("prathi", "ప్రతి", "every", "Loops over each item", "prathi n lo 1..=3 { cheppu(n) }"),
    ("lo", "లో", "in", "Used with prathi, or to ask if something is inside", 'cheppu("a" lo ["a", "b"])'),
    ("alaa", "అలా", "that way", "Loops while a condition stays true",
     "viluva n = 0\nalaa n < 3 { n += 1 }\ncheppu(n)"),
    ("loop", "", "", "Loops until aapu", "viluva n = 0\nloop { n += 1\n    okavela n == 4 { aapu } }\ncheppu(n)"),
    ("aapu", "ఆపు", "stop", "Leaves the loop", "prathi n lo 0..9 { okavela n == 2 { aapu }\n    cheppu(n) }"),
    ("konasaginchu", "కొనసాగించు", "continue", "Goes to the next pass of the loop",
     "prathi n lo 0..3 { okavela n == 1 { konasaginchu }\n    cheppu(n) }"),
    ("karyam", "కార్యం", "work", "Makes a function", "karyam add(a, b) { phalitham a + b }\ncheppu(add(2, 3))"),
    ("phalitham", "ఫలితం", "result", "Gives a value back from a function",
     "karyam twice(n) { phalitham n * 2 }\ncheppu(twice(4))"),
    ("muppu", "", "", "Makes a small function without a name", "cheppu([1, 2].map(muppu(x) => x * 10))"),
    ("tirugu", "తిరుగు", "turn", "Picks one case out of several",
     'tirugu 2 {\n    sthithi 1 => cheppu("one")\n    sthithi 2 => cheppu("two")\n    default => cheppu("many")\n}'),
    ("sthithi", "స్థితి", "state", "One case inside tirugu", 'cheppu(tirugu 7 { sthithi 0..5 => "low" sthithi _ => "high" })'),
    ("default", "", "", "The case for everything else in tirugu", 'cheppu(tirugu 9 { sthithi 1 => "one" default => "other" })'),
    ("prayathninchu", "ప్రయత్నించు", "try", "Runs a block that might fail",
     'prayathninchu { cheppu(1 / 0) } pattuko e { cheppu(e.message) }'),
    ("pattuko", "పట్టుకో", "catch", "Runs when prayathninchu fails",
     'prayathninchu { tappu "no money" } pattuko e { cheppu(e) }'),
    ("vidudala", "విడుదల", "release", "Always runs after prayathninchu",
     'prayathninchu { cheppu("work") } vidudala { cheppu("clean up") }'),
    ("tappu", "తప్పు", "mistake", "Stops with an error", 'prayathninchu { tappu "stop" } pattuko e { cheppu(e.kind, e) }'),
    ("rachana", "రచన", "composition", "Makes a type with named fields",
     "rachana Point { x: Sankhya, y: Sankhya }\nviluva p = Point { x: 1, y: 2 }\np.x = 5\ncheppu(p)"),
    ("adugu", "అడుగు", "step", "Adds functions to a rachana or vishayam. adugu(...) asks for input",
     "rachana Box { side: Sankhya }\nadugu Box {\n    karyam area(self) { self.side ** 2 }\n}\ncheppu(Box(4).area())"),
    ("nerpu", "నేర్పు", "skill", "Lists what a type must be able to do",
     'nerpu Speaks { karyam sound(self) }\nrachana Cat { name: Padam }\nadugu Cat nerpu Speaks {\n'
     '    karyam sound(self) { "meow" }\n}\ncheppu(Cat("Mimi").sound())'),
    ("vishayam", "విషయం", "matter", "Makes a type with a fixed set of values",
     'vishayam Light { Red, Green }\ncheppu(Light.Red == Light.Green)'),
    ("self", "", "", "The value a method was called on", ""),
    ("digumathi", "దిగుమతి", "import", "Uses a module or another .akasha file",
     "digumathi math\ncheppu(math.sqrt(81))"),
    ("vethuku", "వెతుకు", "search", "Picks names out of a module",
     "digumathi sqrt, floor vethuku math\ncheppu(floor(sqrt(90)))"),
    ("egumathi", "ఎగుమతి", "export", "Marks what other files may use",
     "egumathi karyam hello() { cheppu(1) }\nhello()"),
    ("nijam", "నిజం", "truth", "True", "cheppu(3 > 1)"),
    ("abaddham", "అబద్ధం", "lie", "False", "cheppu(3 < 1)"),
    ("shunyam", "శూన్యం", "nothing", "No value", 'viluva x = shunyam\ncheppu(x ?? "empty")'),
]

TYPES: list[tuple[str, str, str, str]] = [
    ("Sankhya", "సంఖ్య", "number", "Whole numbers of any size: 42"),
    ("Dasamsam", "దశాంశం", "decimal", "Decimal numbers: 3.14"),
    ("Padam", "పదం", "word", 'Text: "Namaste"'),
    ("Nijam", "నిజం", "truth", "nijam or abaddham"),
    ("Patrika", "పత్రిక", "paper", "A list: [1, 2, 3]"),
    ("Naksha", "నక్షా", "map", 'Keys and values: {"a": 1}'),
    ("Gumpu", "గుంపు", "group", "Unique values: Gumpu([1, 2])"),
    ("Janta", "జంట", "pair", "A fixed group: (1, 2)"),
    ("Vikalpa", "వికల్పం", "option", "Undu(value) or Ledu. In a type, Vikalpa[Padam] also allows shunyam"),
    ("Phalitham", "ఫలితం", "result", "Sari(value) or Tappu(problem)"),
    ("Byte", "", "", "A whole number from 0 to 255"),
    ("Karyam", "కార్యం", "work", "A function"),
    ("Shunyam", "శూన్యం", "nothing", "Only shunyam"),
]

# signature, what it does, example, what the example prints
FUNCTIONS: list[tuple[str, str, str, str]] = [
    ("cheppu(values...)", "Prints values with spaces between them", 'cheppu("a", 1)', "a 1"),
    ("adugu(question)", "Asks the person running the program for a line of text", "", ""),
    ("parimaanam(items)", "How many items or characters", 'cheppu(parimaanam("abc"))', "3"),
    ("type_of(value)", "The name of a value's type", "cheppu(type_of(1.5))", "Dasamsam"),
    ("Sankhya(value)", "Converts to a whole number", 'cheppu(Sankhya("42") + 1)', "43"),
    ("Dasamsam(value)", "Converts to a decimal number", 'cheppu(Dasamsam("2.5"))', "2.5"),
    ("Padam(value)", "Converts to text", 'cheppu(Padam(5) + "!")', "5!"),
    ("Nijam(value)", "Converts to nijam or abaddham", "cheppu(Nijam(0))", "abaddham"),
    ("Byte(value)", "Converts to a number from 0 to 255", "cheppu(Byte(200))", "200"),
    ("Patrika(items)", "Makes a list", "cheppu(Patrika(1..4))", "[1, 2, 3]"),
    ("Janta(items)", "Makes a Janta", "cheppu(Janta([1, 2]))", "(1, 2)"),
    ("Gumpu(items)", "Makes a set of unique values", "cheppu(Gumpu([1, 1, 2]))", "Gumpu(1, 2)"),
    ("Naksha(pairs)", "Makes a map from pairs", 'cheppu(Naksha([("a", 1)]))', "{a: 1}"),
    ("range(start, end, step)", "A list of whole numbers", "cheppu(range(10, 0, -3))", "[10, 7, 4, 1]"),
    ("motham(numbers)", "Adds numbers up", "cheppu(motham([1, 2, 3]))", "6"),
    ("peddadi(values)", "The largest value", "cheppu(peddadi(3, 9, 4))", "9"),
    ("chinnadi(values)", "The smallest value", "cheppu(chinnadi([3, 9, 4]))", "3"),
    ("pari(condition, message)", "Stops with an error unless the condition is true",
     'pari(1 < 2, "maths is broken")\ncheppu("fine")', "fine"),
    ("Sari(value)", "A result that worked", "cheppu(Sari(1).ok)", "nijam"),
    ("Tappu(problem)", "A result that failed", 'cheppu(Tappu("no").or_else(0))', "0"),
    ("Undu(value)", "An option that has a value", "cheppu(Undu(1).unwrap())", "1"),
    ("bayatapettu(secret)", "Reveals a rahasyam", 'rahasyam k = "x"\ncheppu(bayatapettu(k))', "x"),
    ("environment(name)", "Reads an environment variable. Studio and command line only", "", ""),
]

# type -> (signature, what it does, example, what it prints)
METHODS: dict[str, list[tuple[str, str, str, str]]] = {
    "Patrika": [
        ("push(value)", "Adds to the end. Also cherchu", "viluva a = [1]\na.push(2)\ncheppu(a)", "[1, 2]"),
        ("pop()", "Removes and returns the last item. Also rosi", "cheppu([1, 2].pop())", "2"),
        ("insert(position, value)", "Adds at a position", "viluva a = [1, 3]\na.insert(1, 2)\ncheppu(a)", "[1, 2, 3]"),
        ("remove(value)", "Removes the first match", "viluva a = [1, 2]\na.remove(1)\ncheppu(a)", "[2]"),
        ("remove_at(position)", "Removes and returns one item", "cheppu([5, 6].remove_at(0))", "5"),
        ("clear()", "Removes everything", "viluva a = [1]\na.clear()\ncheppu(a)", "[]"),
        ("copy()", "A separate copy", "viluva a = [1]\nviluva b = a.copy()\nb.push(2)\ncheppu(a)", "[1]"),
        ("length()", "How many items. Also parimaanam", "cheppu([1, 2].length())", "2"),
        ("first()", "The first item, or shunyam", "cheppu([4, 5].first())", "4"),
        ("last()", "The last item, or shunyam", "cheppu([4, 5].last())", "5"),
        ("contains(value)", "Is it in the list? Also undu", "cheppu([1, 2].contains(2))", "nijam"),
        ("index_of(value)", "Where it is, or -1", "cheppu([4, 5].index_of(5))", "1"),
        ("count(value)", "How many times it appears", "cheppu([1, 1, 2].count(1))", "2"),
        ("map(fn)", "Changes every item", "cheppu([1, 2].map(muppu(x) => x + 1))", "[2, 3]"),
        ("filter(fn)", "Keeps the items that pass", "cheppu([1, 2, 3].filter(muppu(x) => x > 1))", "[2, 3]"),
        ("reduce(fn, start)", "Combines everything into one value",
         "cheppu([1, 2, 3].reduce(muppu(a, x) => a * x, 1))", "6"),
        ("each(fn)", "Calls a function with every item", "[1, 2].each(cheppu)", "1\n2"),
        ("find(fn)", "The first item that passes, or shunyam", "cheppu([1, 5, 9].find(muppu(x) => x > 3))", "5"),
        ("any(fn)", "Does any item pass?", "cheppu([1, 5].any(muppu(x) => x > 3))", "nijam"),
        ("all(fn)", "Does every item pass?", "cheppu([1, 5].all(muppu(x) => x > 3))", "abaddham"),
        ("sort(by)", "A sorted copy. by is optional", 'cheppu(["bb", "a"].sort(muppu(s) => s.length()))', "[a, bb]"),
        ("reverse()", "A reversed copy", "cheppu([1, 2].reverse())", "[2, 1]"),
        ("sum()", "Adds the numbers. Also motham", "cheppu([1, 2].sum())", "3"),
        ("max()", "The largest item. Also peddadi", "cheppu([1, 7].max())", "7"),
        ("min()", "The smallest item. Also chinnadi", "cheppu([1, 7].min())", "1"),
        ("unique()", "Without repeats", "cheppu([1, 1, 2].unique())", "[1, 2]"),
        ("join(text)", "Joins the items as text", 'cheppu([1, 2].join("-"))', "1-2"),
        ("chunk(size)", "Splits into smaller lists", "cheppu([1, 2, 3].chunk(2))", "[[1, 2], [3]]"),
        ("zip(other)", "Pairs up two lists", 'cheppu([1, 2].zip(["a", "b"]))', "[(1, a), (2, b)]"),
        ("flatten()", "Opens up lists inside the list", "cheppu([[1], [2, 3]].flatten())", "[1, 2, 3]"),
        ("group_by(fn)", "Sorts items into groups",
         'cheppu([1, 2, 3].group_by(muppu(x) => okavela x % 2 == 0 { "even" } lekapothe { "odd" }))',
         "{odd: [1, 3], even: [2]}"),
    ],
    "Padam": [
        ("length()", "How many characters. Also parimaanam", 'cheppu("abc".length())', "3"),
        ("upper()", "Capital letters", 'cheppu("abc".upper())', "ABC"),
        ("lower()", "Small letters", 'cheppu("ABC".lower())', "abc"),
        ("title()", "A capital letter on each word", 'cheppu("ravi kumar".title())', "Ravi Kumar"),
        ("strip()", "Without spaces at the ends. Also trim", 'cheppu("  hi ".strip() + "!")', "hi!"),
        ("split(text)", "Cuts into a list", 'cheppu("a,b".split(","))', "[a, b]"),
        ("lines()", "One item per line", 'cheppu("a\\nb".lines())', "[a, b]"),
        ("chars()", "One item per character", 'cheppu("ab".chars())', "[a, b]"),
        ("contains(text)", "Is it inside? Also undu", 'cheppu("akasha".contains("sha"))', "nijam"),
        ("starts_with(text)", "Does it begin with this?", 'cheppu("akasha".starts_with("ak"))', "nijam"),
        ("ends_with(text)", "Does it end with this?", 'cheppu("akasha".ends_with("ak"))', "abaddham"),
        ("index_of(text)", "Where it is, or -1", 'cheppu("akasha".index_of("sha"))', "3"),
        ("count(text)", "How many times it appears", 'cheppu("akasha".count("a"))', "3"),
        ("replace(old, new)", "Swaps some text", 'cheppu("cat".replace("c", "b"))', "bat"),
        ("repeat(times)", "Repeats the text", 'cheppu("ab".repeat(3))', "ababab"),
        ("reverse()", "Backwards", 'cheppu("abc".reverse())', "cba"),
        ("pad_left(width, fill)", "Fills the left side up to a width", 'cheppu("7".pad_left(3, "0"))', "007"),
        ("pad_right(width, fill)", "Fills the right side up to a width", 'cheppu("7".pad_right(3, ".") + "|")', "7..|"),
        ("is_number()", "Could this be a number?", 'cheppu("4.5".is_number())', "nijam"),
        ("is_empty()", "Is it empty or only spaces?", 'cheppu(" ".is_empty())', "nijam"),
        ("code()", "The number behind one character", 'cheppu("A".code())', "65"),
    ],
    "Naksha": [
        ("get(key, fallback)", "The value, or the fallback", 'cheppu({"a": 1}.get("b", 0))', "0"),
        ("set(key, value)", "Adds or changes a value", 'viluva m = {}\nm.set("a", 1)\ncheppu(m)', "{a: 1}"),
        ("remove(key)", "Removes and returns a value", 'cheppu({"a": 1}.remove("a"))', "1"),
        ("contains(key)", "Is the key there? Also undu", 'cheppu({"a": 1}.contains("a"))', "nijam"),
        ("keys()", "All the keys", 'cheppu({"a": 1}.keys())', "[a]"),
        ("values()", "All the values", 'cheppu({"a": 1}.values())', "[1]"),
        ("entries()", "All the pairs", 'cheppu({"a": 1}.entries())', "[(a, 1)]"),
        ("length()", "How many pairs. Also parimaanam", 'cheppu({"a": 1}.length())', "1"),
        ("merge(other)", "Both maps together", 'cheppu({"a": 1}.merge({"b": 2}))', "{a: 1, b: 2}"),
        ("copy()", "A separate copy", 'cheppu({"a": 1}.copy())', "{a: 1}"),
    ],
    "Gumpu": [
        ("add(value)", "Adds a value. Also cherchu", "viluva s = Gumpu()\ns.add(1)\ncheppu(s)", "Gumpu(1)"),
        ("remove(value)", "Removes a value", "viluva s = Gumpu([1, 2])\ns.remove(1)\ncheppu(s)", "Gumpu(2)"),
        ("union(other)", "Everything in either", "cheppu(Gumpu([1]).union([2]))", "Gumpu(1, 2)"),
        ("common(other)", "Only what both have", "cheppu(Gumpu([1, 2]).common([2, 3]))", "Gumpu(2)"),
        ("minus(other)", "What the other lacks", "cheppu(Gumpu([1, 2]).minus([2]))", "Gumpu(1)"),
        ("to_list()", "As a Patrika", "cheppu(Gumpu([1, 2]).to_list())", "[1, 2]"),
    ],
    "Numbers": [
        ("round(places)", "Rounds. places is optional", "cheppu(3.14159.round(2))", "3.14"),
        ("abs()", "Without the minus sign", "viluva n = -5\ncheppu(n.abs())", "5"),
    ],
    "Results": [
        ("or_else(fallback)", "The value, or the fallback if it failed", 'cheppu(Tappu("x").or_else(5))', "5"),
        ("unwrap()", "The value, or an error if it failed", "cheppu(Sari(5).unwrap())", "5"),
        ("is_ok()", "Did it work?", "cheppu(Sari(5).is_ok())", "nijam"),
    ],
}

MODULES: dict[str, tuple[str, list[tuple[str, str, str, str]]]] = {
    "math": ("Maths", [
        ("sqrt(n)", "Square root", "cheppu(math.sqrt(16))", "4.0"),
        ("pow(a, b)", "a to the power b", "cheppu(math.pow(2, 5))", "32"),
        ("floor(n)", "Rounds down", "cheppu(math.floor(2.9))", "2"),
        ("ceil(n)", "Rounds up", "cheppu(math.ceil(2.1))", "3"),
        ("round(n, places)", "Rounds", "cheppu(math.round(2.567, 1))", "2.6"),
        ("div(a, b)", "Divides and drops the remainder", "cheppu(math.div(7, 2))", "3"),
        ("abs(n)", "Without the minus sign", "cheppu(math.abs(-4))", "4"),
        ("max(values)", "The largest", "cheppu(math.max(1, 5))", "5"),
        ("min(values)", "The smallest", "cheppu(math.min(1, 5))", "1"),
        ("gcd(a, b)", "Greatest common divisor", "cheppu(math.gcd(12, 18))", "6"),
        ("lcm(a, b)", "Least common multiple", "cheppu(math.lcm(4, 6))", "12"),
        ("factorial(n)", "1 x 2 x ... x n", "cheppu(math.factorial(5))", "120"),
        ("is_prime(n)", "Is it a prime number?", "cheppu(math.is_prime(97))", "nijam"),
        ("log(n, base)", "Logarithm. Natural if there is no base", "cheppu(math.log(1))", "0.0"),
        ("log10(n)", "Logarithm to base 10", "cheppu(math.log10(1000))", "3.0"),
        ("log2(n)", "Logarithm to base 2", "cheppu(math.log2(8))", "3.0"),
        ("exp(n)", "e to the power n", "cheppu(math.exp(0))", "1.0"),
        ("sin(n)", "Sine, in radians", "cheppu(math.sin(0))", "0.0"),
        ("cos(n)", "Cosine, in radians", "cheppu(math.cos(0))", "1.0"),
        ("tan(n)", "Tangent, in radians", "cheppu(math.tan(0))", "0.0"),
        ("asin(n)", "Inverse sine", "cheppu(math.asin(0))", "0.0"),
        ("acos(n)", "Inverse cosine", "cheppu(math.acos(1))", "0.0"),
        ("atan(n)", "Inverse tangent", "cheppu(math.atan(0))", "0.0"),
        ("atan2(y, x)", "The angle to a point", "cheppu(math.atan2(0, 1))", "0.0"),
        ("hypot(a, b)", "The long side of a right triangle", "cheppu(math.hypot(3, 4))", "5.0"),
        ("degrees(n)", "Radians to degrees", "cheppu(math.degrees(math.pi))", "180.0"),
        ("radians(n)", "Degrees to radians", "cheppu(math.radians(0))", "0.0"),
        ("pi", "3.14159...", "cheppu(f\"{math.pi:.2f}\")", "3.14"),
        ("e", "2.71828...", "cheppu(f\"{math.e:.2f}\")", "2.72"),
    ]),
    "random": ("Chance", [
        ("whole(low, high)", "A whole number, ends included", "cheppu(random.whole(3, 3))", "3"),
        ("number()", "A decimal from 0 up to 1", "cheppu(random.number() < 1)", "nijam"),
        ("choice(items)", "Picks one item", "cheppu(random.choice([7]))", "7"),
        ("shuffle(items)", "A shuffled copy", "cheppu(random.shuffle([1]))", "[1]"),
        ("seed(value)", "Makes the same choices every time", "random.seed(1)\ncheppu(random.whole(5, 5))", "5"),
    ]),
    "json": ("Reading and writing JSON", [
        ("text(value, indent)", "A value as JSON", 'cheppu(json.text({"a": [1, nijam]}))', '{"a": [1, true]}'),
        ("parse(text)", "JSON as a value", 'cheppu(json.parse("[1, 2]").sum())', "3"),
    ]),
    "date": ("Dates", [
        ("today()", "Now, as a Naksha with year, month, day, hour, minute, second, weekday",
         "cheppu(date.today().year > 2000)", "nijam"),
        ("parse(text)", "Reads a date", 'cheppu(date.parse("2026-08-15").weekday)', "Saturday"),
        ("days_between(a, b)", "Days from one date to another",
         'cheppu(date.days_between("2026-01-01", "2026-01-31"))', "30"),
    ]),
    "time": ("Time", [
        ("now()", "Seconds since 1970", "cheppu(time.now() > 0)", "nijam"),
        ("sleep(seconds)", "Waits", "time.sleep(0)\ncheppu(1)", "1"),
    ]),
    "string": ("Text tools", [
        ("format(template, values...)", "Fills in each {}", 'cheppu(string.format("{} is {}", "Sky", "blue"))', "Sky is blue"),
        ("repeat(text, times)", "Repeats text", 'cheppu(string.repeat("=", 5))', "====="),
        ("from_code(number)", "The character for a number", "cheppu(string.from_code(65))", "A"),
    ]),
    "io": ("Files. Studio and command line only", [
        ("read(path)", "The whole file as text", "", ""), ("lines(path)", "The file as a list of lines", "", ""),
        ("write(path, value)", "Replaces the file", "", ""), ("append(path, value)", "Adds to the end", "", ""),
        ("exists(path)", "Is there a file?", "", ""), ("list(folder)", "Names in a folder", "", ""),
        ("delete(path)", "Deletes the file", "", ""),
    ]),
    "os": ("The computer. Studio and command line only", [
        ("env(name)", "Reads an environment variable", "", ""), ("cwd()", "The current folder", "", ""),
        ("args()", "Words after the file name on the command line", "", ""),
    ]),
}

SAMPLES: list[dict[str, str]] = [
    {"group": "Start here", "title": "Namaste", "code": '''-- Press Run to see what this prints.
cheppu("Namaste, Akasha!")

viluva peru = "Ravi"
viluva vayasu = 21

okavela vayasu >= 18 {
    cheppu(f"{peru} can vote.")
} lekapothe {
    cheppu(f"{peru} can vote in {18 - vayasu} years.")
}
'''},
    {"group": "Start here", "title": "Loops", "code": '''-- 1..=5 includes the 5. 1..5 would stop at 4.
prathi n lo 1..=5 {
    cheppu("*".repeat(n))
}

-- Looping with a position
prathi i, pandu lo ["mamidi", "arati", "jama"] {
    cheppu(f"{i + 1}. {pandu}")
}

-- alaa keeps going while the condition is true
viluva rockets = 3
alaa rockets > 0 {
    cheppu(f"{rockets}...")
    rockets -= 1
}
cheppu("Ayipoyindi!")
'''},
    {"group": "Start here", "title": "Guess the number", "code": '''-- A game. Type your guess when it asks.
digumathi random

viluva number = random.whole(1, 20)
viluva tries = 0

loop {
    viluva guess = adugu("Guess (1 to 20): ")
    okavela kaadu guess.is_number() {
        cheppu("That is not a number.")
        konasaginchu
    }
    tries += 1
    viluva n = Sankhya(guess)
    okavela n == number { aapu }
    cheppu(okavela n < number { "Higher" } lekapothe { "Lower" })
}
cheppu(f"Correct! It took you {tries}.")
'''},
    {"group": "Functions", "title": "Functions", "code": '''karyam greet(peru: Padam, greeting = "Namaste") {
    phalitham f"{greeting}, {peru}!"
}

cheppu(greet("Sita"))
cheppu(greet("Sita", "Shubhodayam"))

-- A function can call itself
karyam factorial(n: Sankhya): Sankhya {
    okavela n <= 1 { phalitham 1 }
    phalitham n * factorial(n - 1)
}
cheppu(f"20! = {factorial(20):,}")
'''},
    {"group": "Functions", "title": "Functions that remember", "code": '''-- make_counter gives back a function that keeps its own total.
karyam make_counter() {
    viluva total = 0
    phalitham muppu(amount = 1) => {
        total += amount
        phalitham total
    }
}

viluva apples = make_counter()
viluva mangoes = make_counter()

apples()
apples(4)
mangoes(10)

cheppu("apples ", apples(0))
cheppu("mangoes", mangoes(0))
'''},
    {"group": "Data", "title": "Marks list", "code": '''digumathi math

viluva marks = [
    {"peru": "Ravi", "score": 82},
    {"peru": "Sita", "score": 95},
    {"peru": "Anil", "score": 58},
    {"peru": "Divya", "score": 71},
]

viluva ranked = marks.sort(muppu(m) => -m.score)
prathi i, m lo ranked {
    viluva bar = "#".repeat(math.div(m.score, 5))
    cheppu(f"{i + 1}. {m.peru:<6} {m.score:>3} {bar}")
}

viluva scores = marks.map(muppu(m) => m.score)
cheppu(f"Average {scores.sum() / scores.length():.1f}")
'''},
    {"group": "Data", "title": "Count the words", "code": '''viluva text = "akasha is the sky and the sky is wide"

viluva counts = {}
prathi word lo text.split() {
    counts[word] = counts.get(word, 0) + 1
}

prathi word, times lo counts {
    okavela times > 1 { cheppu(f"{word}: {times}") }
}
'''},
    {"group": "Types", "title": "Bank account", "code": '''rachana Account {
    owner: Padam,
    balance: Sankhya
}

adugu Account {
    karyam open(owner) { phalitham Account(owner, 0) }

    karyam deposit(self, amount: Sankhya) {
        self.balance += amount
        phalitham self
    }

    karyam withdraw(self, amount: Sankhya) {
        okavela amount > self.balance {
            tappu f"{self.owner} has only Rs {self.balance}"
        }
        self.balance -= amount
        phalitham self
    }
}

viluva a = Account.open("Lakshmi")
a.deposit(500).withdraw(120)
cheppu(a)

prayathninchu {
    a.withdraw(1000)
} pattuko problem {
    cheppu("Refused:", problem)
}
'''},
    {"group": "Types", "title": "Shapes", "code": '''digumathi math

vishayam Shape {
    Circle(Dasamsam),
    Box(Dasamsam, Dasamsam),
    Dot
}

karyam area(shape: Shape): Dasamsam {
    phalitham tirugu shape {
        sthithi Shape.Circle(r) => math.pi * r ** 2
        sthithi Shape.Box(w, h) => w * h
        sthithi Shape.Dot       => 0
    }
}

prathi s lo [Shape.Circle(2), Shape.Box(3, 4), Shape.Dot] {
    cheppu(f"{Padam(s):<18} area {area(s):>6.2f}")
}
'''},
    {"group": "Errors", "title": "Sari or Tappu", "code": '''-- A function that can fail says so in its result.
karyam read_age(text: Padam) {
    okavela kaadu text.is_number() { phalitham Tappu(f"'{text}' is not a number") }
    viluva age = Sankhya(text)
    okavela age < 0 leda age > 120 { phalitham Tappu(f"{age} is not a real age") }
    phalitham Sari(age)
}

-- '?' takes the value out, or passes the problem to whoever called.
karyam birth_year(text) {
    phalitham Sari(2026 - read_age(text)?)
}

prathi entry lo ["30", "abc", "300"] {
    tirugu birth_year(entry) {
        sthithi Sari(year) => cheppu(f"Born around {year}")
        sthithi Tappu(why) => cheppu(f"Problem: {why}")
    }
}
'''},
    {"group": "Programs", "title": "Prime numbers", "code": '''-- The sieve of Eratosthenes
karyam primes_up_to(limit: Sankhya): Patrika[Sankhya] {
    viluva is_prime = [nijam] * (limit + 1)

    viluva n = 2
    alaa n * n <= limit {
        okavela is_prime[n] {
            prathi m lo range(n * n, limit + 1, n) { is_prime[m] = abaddham }
        }
        n += 1
    }
    phalitham (2..=limit).filter(muppu(i) => is_prime[i])
}

viluva found = primes_up_to(100)
prathi row lo found.chunk(5) {
    cheppu(row.map(muppu(p) => Padam(p).pad_left(4)).join(""))
}
cheppu(f"{found.length()} primes")
'''},
    {"group": "Programs", "title": "Tower of Hanoi", "code": '''viluva moves = 0

karyam move(discs, from, to, spare) {
    okavela discs == 0 { phalitham }
    move(discs - 1, from, spare, to)
    moves += 1
    cheppu(f"{moves:>2}. disc {discs}: {from} to {to}")
    move(discs - 1, spare, to, from)
}

move(3, "A", "C", "B")
cheppu(f"Done in {moves} moves")
'''},
]


def _parts(rows, *names):
    return [dict(zip(names, row)) for row in rows]


def reference() -> dict:
    """Everything above, ready to become language.json for the editors."""
    return {
        "version": VERSION,
        "keywords": _parts(KEYWORDS, "name", "script", "meaning", "does", "example"),
        "types": _parts(TYPES, "name", "script", "meaning", "does"),
        "functions": _parts(FUNCTIONS, "signature", "does", "example", "prints"),
        "methods": {t: _parts(rows, "signature", "does", "example", "prints") for t, rows in METHODS.items()},
        "modules": {m: {"about": about, "members": _parts(rows, "signature", "does", "example", "prints")}
                    for m, (about, rows) in MODULES.items()},
        "samples": SAMPLES,
    }
