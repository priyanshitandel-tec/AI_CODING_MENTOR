import streamlit as st
import streamlit.components.v1 as components
import os, re, json, sys, subprocess, tempfile, random, time, sqlite3, base64, io, platform, html
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, timedelta, date
from typing import Optional, Dict, List, Any, Tuple
import urllib.request
import urllib.error
import ocr_engine
# ----------------------------- CONFIG --------------------------------------
PISTON_URL = os.environ.get("PISTON_URL", "https://emkc.org/api/v2/piston/execute")
GENERAL_MODEL = "Qwen/Qwen2.5-3B-Instruct"
CODER_MODEL   = "Qwen/Qwen2.5-Coder-7B-Instruct"
VISION_MODEL  = "Qwen/Qwen2-VL-7B-Instruct"
# Ollama runs locally on the user's laptop. Override these with environment variables if needed.
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL_DEFAULT = os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:7b")
ADMIN_NAME, ADMIN_PASS = "AIOT", "123456"
DB = "mentor.db"
MIN_PASS_SCORE = 70
CHART_HEIGHT = 360
SYSTEM_GENERAL = "You are the AI Coding Mentor, a friendly programming tutor. Be encouraging, concise and clear."
SYSTEM_CODER   = ("You are a precise coding agent. Follow the user’s exact programming goal; never substitute a different example or task. "
                "Generate complete, runnable code in the requested language. If requirements are ambiguous, make sensible assumptions and implement the requested behavior. "
                "Do not return a prime-number example unless the user specifically asks for prime-number code.")
VISION_PROMPT  = ("You are the AI Coding Mentor. Look at this screenshot carefully. "
"If it shows CODE: explain what it does and give an improved version in a ``` code block. "
"If it shows an ERROR/traceback: 1) name the error, 2) explain the cause in one simple sentence, "
"3) reply with the FULL FIXED code in a ``` code block.")
LANGS: Dict[str, Tuple[str, str]] = {
"Python":     ("🐍", "Most Popular"),
"C":          ("⚙️", "Learn C Programming"),
"C++":        ("🔷", "Object Oriented"),
"Java":       ("", "Write Once, Run Anywhere"),
"JavaScript": ("🟨", "Web Development"),
}
EDITOR_SAMPLES = {
"Python":     "# Factorial of a number\ndef factorial(n):\n    if n == 0:\n        return 1\n    else:\n        return n * factorial(n - 1)\n\nnum = int(input(\"Enter a number: \"))\nresult = factorial(num)\nprint(f\"Factorial of {num} is {result}\")",
"C":          "#include <stdio.h>\nint main() {\n    int n = 5;\n    printf(\"Hello from C: %d\\n\", n * 2);\n    return 0;\n}",
"C++":        "#include <iostream>\nint main() {\n    std::cout << \"Hello from C++\" << std::endl;\n    return 0;\n}",
"Java":       "public class Main {\n    public static void main(String[] args) {\n        System.out.println(\"Hello from Java\");\n    }\n}",
"JavaScript": "function greet(name) {\n    return `Hello ${name}!`;\n}\nconsole.log(greet('Mentor'));",
}
# Question Bank for each language
QB: Dict[str, List[Dict[str, Any]]] = {
"Python": [
dict(q="What will be the output of the following code?\nprint(2 ** 3 ** 2)", o=["64","512","36","128"], a=1),
dict(q="Which keyword is used to define a function in Python?", o=["func","def","function","define"], a=1),
dict(q="What is the output of len([1, 2, 3]) + 1?", o=["3","4","5","Error"], a=1),
dict(q="Which of the following is a mutable data type?", o=["tuple","str","list","int"], a=2),
dict(q="What is the file extension for Python files?", o=[".pt",".py",".python",".pyt"], a=1),
dict(q="Which symbol is used to create a comment in Python?", o=["//","#","--","/*"], a=1),
dict(q="What does the `len()` function do?", o=["Returns the data type","Returns the length/size","Converts to int","Prints output"], a=1),
dict(q="How do you create an empty list in Python?", o=["{}","()","[]","list{}"], a=2),
dict(q="Which keyword is used to handle exceptions?", o=["catch","try","except","handle"], a=2),
dict(q="What is the output of `print(type(5))`?", o=["<class 'int'>","int","5","number"], a=0),
dict(q="Which of these is a boolean value?", o=["'True'","1.0","True","'False'"], a=2),
dict(q="How do you start a while loop?", o=["while (cond)","while cond:","loop while","do while"], a=1),
],
"C": [
dict(q="Which function is used to print output in C?", o=["echo","printf","cout","print"], a=1),
dict(q="What is the size of `int` on most 64-bit systems?", o=["2 bytes","4 bytes","8 bytes","1 byte"], a=1),
dict(q="Which header file is required for printf()?", o=["<conio.h>","<stdio.h>","<stdlib.h>","<math.h>"], a=1),
dict(q="Which symbol is used to declare a pointer?", o=["&","*","@","#"], a=1),
dict(q="What is the size of a `char` data type?", o=["1 byte","2 bytes","4 bytes","8 bytes"], a=0),
dict(q="How do you write a single-line comment in C?", o=["#","//","<!--","--"], a=1),
dict(q="Which operator returns the memory address of a variable?", o=["*","&","%","@"], a=1),
dict(q="Which function reads a single character from standard input?", o=["scanf()","getchar()","read()","input()"], a=1),
dict(q="What is the default return type of the `main()` function?", o=["void","float","int","char"], a=2),
dict(q="Which keyword is used to define a constant?", o=["constant","const","final","static"], a=1),
dict(q="Which loop checks the condition before executing the block?", o=["do-while","while","repeat","foreach"], a=1),
dict(q="What does `sizeof()` return?", o=["Value of variable","Memory size in bytes","Data type","Address"], a=1),
],
"C++": [
dict(q="Which operator is used to allocate memory dynamically in C++?", o=["malloc","new","alloc","create"], a=1),
dict(q="What does `std::cout` belong to?", o=["<stdio.h>","<iostream>","<ostream.h>","<conio.h>"], a=1),
dict(q="Which feature allows function overloading?", o=["Encapsulation","Polymorphism","Inheritance","Abstraction"], a=1),
dict(q="Which operator is used for scope resolution?", o=[".","->","::","=>"], a=2),
dict(q="What is the object-oriented equivalent of a C struct?", o=["union","class","enum","namespace"], a=1),
dict(q="Which header file is required to use `std::string`?", o=["<string.h>","<string>","<str>","<text>"], a=1),
dict(q="Which operator is used to insert data into an output stream?", o=[">>","<<","->","::"], a=1),
dict(q="What is a destructor in C++?", o=["A function that builds objects","A function that cleans up objects","A class type","A memory leak"], a=1),
dict(q="How do you prevent a variable from being modified?", o=["static","const","final","volatile"], a=1),
dict(q="Which syntax is used to inherit from a base class?", o=["class B extends A","class B : public A","class B inherits A","class B -> A"], a=1),
dict(q="What does `cin` do?", o=["Prints output","Reads user input","Clears screen","Ends program"], a=1),
dict(q="Which keyword creates an object on the heap?", o=["create","make","new","malloc"], a=2),
],
"Java": [
dict(q="Which method is the entry point of a Java program?", o=["start()","main()","run()","init()"], a=1),
dict(q="Java code is compiled into?", o=["Machine code","Bytecode","Assembly","HTML"], a=1),
dict(q="Which keyword is used to create a class in Java?", o=["class","Class","cls","object"], a=0),
dict(q="Which keyword is used to inherit a class?", o=["implements","extends","inherits","super"], a=1),
dict(q="What is the size of an `int` in Java?", o=["2 bytes","4 bytes","8 bytes","Depends on OS"], a=1),
dict(q="Which package is imported by default?", o=["java.util","java.io","java.lang","java.net"], a=2),
dict(q="How do you compare the contents of two strings?", o=["==",".equals()",".compare()","==="], a=1),
dict(q="What is the superclass of all classes in Java?", o=["Base","Super","Object","Parent"], a=2),
dict(q="Which keyword is used to implement an interface?", o=["extends","implements","interface","uses"], a=1),
dict(q="What does the `final` keyword mean for a variable?", o=["It is private","It is a constant","It is static","It is global"], a=1),
dict(q="Which block is used to handle exceptions?", o=["try-catch","throw","catch-only","try-throw"], a=0),
dict(q="Which keyword allocates memory for an object?", o=["alloc","create","new","make"], a=2),
],
"JavaScript": [
dict(q="Which keyword declares a block-scoped variable in JS?", o=["var","let","static","dim"], a=1),
dict(q="What does `console.log(typeof [])` print?", o=["array","object","list","undefined"], a=1),
dict(q="Which symbol starts a template literal?", o=["'","\"","`","~"], a=2),
dict(q="How do you declare a constant in JavaScript?", o=["constant","const","final","let"], a=1),
dict(q="Which method adds an element to the end of an array?", o=["pop()","push()","shift()","append()"], a=1),
dict(q="What does `NaN` stand for?", o=["Not a Number","No available Node","New Array Notation","Null and None"], a=0),
dict(q="Which operator strictly checks both value and type?", o=["==","===","!=","="], a=1),
dict(q="How do you write a single-line comment?", o=["#","//","<!--","--"], a=1),
dict(q="Which function parses a string into an integer?", o=["toInt()","parseInt()","str()","Number()"], a=1),
dict(q="What event fires when an HTML page finishes loading?", o=["onstart","onready","onload","onopen"], a=2),
dict(q="Which method removes the last element from an array?", o=["pop()","push()","shift()","splice()"], a=0),
dict(q="What is the DOM?", o=["Data Object Model","Document Object Model","Display Order Map","Dynamic Object Method"], a=1),
],
}

# ----------------------------- DIFFICULTY QUIZ BANKS -----------------------------
# The original QB contains 12 questions per language. The following additions
# bring Easy and Medium banks to 20 questions each. ADVANCED_QB already has 20.
EXTRA_EASY_QB: Dict[str, List[Dict[str, Any]]] = {'Python': [{'q': "Which function converts text like '5' to an integer?", 'o': ['str()', 'int()', 'float()', 'bool()'], 'a': 1}, {'q': 'Which brackets create a tuple?', 'o': ['[]', '{}', '()', '<>'], 'a': 2}, {'q': "Which operator means 'not equal' in Python?", 'o': ['<>', '!=', '!==', '~='], 'a': 1}, {'q': 'What keyword stops the current loop iteration and moves to the next one?', 'o': ['stop', 'continue', 'next', 'skip'], 'a': 1}, {'q': 'Which method adds one item to the end of a list?', 'o': ['add()', 'append()', 'insertEnd()', 'push()'], 'a': 1}, {'q': 'What value does `bool(0)` produce?', 'o': ['True', 'False', '0', 'None'], 'a': 1}, {'q': 'Which keyword imports a module?', 'o': ['include', 'using', 'import', 'require'], 'a': 2}, {'q': 'What does `input()` normally return?', 'o': ['int', 'str', 'bool', 'list'], 'a': 1}], 'C': [{'q': 'Which format specifier prints a character?', 'o': ['%d', '%c', '%f', '%s'], 'a': 1}, {'q': 'Which keyword exits a loop immediately?', 'o': ['stop', 'break', 'exitloop', 'end'], 'a': 1}, {'q': 'Which operator performs logical AND in C?', 'o': ['&&', 'and', '&', '||'], 'a': 0}, {'q': 'Which function reads formatted input?', 'o': ['printf()', 'scanf()', 'getchar()', 'puts()'], 'a': 1}, {'q': 'Which keyword declares a variable that cannot be modified through that declaration?', 'o': ['fixed', 'const', 'readonly', 'final'], 'a': 1}, {'q': 'Which brackets define an array?', 'o': ['()', '{}', '[]', '<>'], 'a': 2}, {'q': 'What does `return 0;` from main commonly indicate?', 'o': ['Program ended successfully', 'Loop failed', 'Memory was freed', 'Input was invalid'], 'a': 0}, {'q': 'Which operator means logical OR in C?', 'o': ['&&', '||', '|', 'or'], 'a': 1}], 'C++': [{'q': 'Which keyword is used to define a class?', 'o': ['object', 'class', 'structtype', 'define'], 'a': 1}, {'q': 'Which operator accesses a member through an object?', 'o': ['.', '->', '::', '#'], 'a': 0}, {'q': 'Which keyword is commonly used for a constant variable?', 'o': ['fixed', 'const', 'constant', 'final'], 'a': 1}, {'q': 'Which container stores a sequence of elements and can grow dynamically?', 'o': ['std::vector', 'std::map', 'std::set', 'std::pair'], 'a': 0}, {'q': 'Which stream is normally used for keyboard input?', 'o': ['std::cout', 'std::cin', 'std::cerr', 'std::clog'], 'a': 1}, {'q': 'Which keyword is used to return a value from a function?', 'o': ['send', 'return', 'yield', 'back'], 'a': 1}, {'q': 'Which symbol begins a single-line comment in C++?', 'o': ['#', '//', '<!--', '--'], 'a': 1}, {'q': 'What does `std::endl` do?', 'o': ['Ends the current line', 'Ends the program', 'Deletes a variable', 'Reads input'], 'a': 0}], 'Java': [{'q': 'Which keyword declares an integer variable?', 'o': ['number', 'int', 'integer', 'num'], 'a': 1}, {'q': 'Which method prints text followed by a new line?', 'o': ['System.print()', 'System.println()', 'console.log()', 'printLine()'], 'a': 1}, {'q': 'Which keyword creates an object?', 'o': ['make', 'new', 'create', 'object'], 'a': 1}, {'q': 'Which operator checks equality for primitive values?', 'o': ['=', '==', '===', 'equals'], 'a': 1}, {'q': 'Which keyword skips to the next loop iteration?', 'o': ['skip', 'continue', 'next', 'pass'], 'a': 1}, {'q': 'Which keyword exits a loop?', 'o': ['stop', 'break', 'exit', 'leave'], 'a': 1}, {'q': 'Which type stores true or false?', 'o': ['bool', 'boolean', 'bit', 'logical'], 'a': 1}, {'q': "Which keyword is used to declare a method's return type as no value?", 'o': ['none', 'null', 'void', 'empty'], 'a': 2}], 'JavaScript': [{'q': 'Which keyword declares a variable that can be reassigned?', 'o': ['const', 'let', 'fixed', 'define'], 'a': 1}, {'q': 'Which function prints a message to the browser console?', 'o': ['print()', 'console.log()', 'echo()', 'display()'], 'a': 1}, {'q': 'Which method adds an item to the end of an array?', 'o': ['push()', 'append()', 'add()', 'insert()'], 'a': 0}, {'q': 'Which keyword exits a loop?', 'o': ['stop', 'break', 'exit', 'leave'], 'a': 1}, {'q': 'Which operator performs addition?', 'o': ['+', '&', 'add', '++'], 'a': 0}, {'q': 'What value represents an intentional empty value?', 'o': ['empty', 'null', 'void', 'blank'], 'a': 1}, {'q': 'Which keyword declares a function?', 'o': ['def', 'function', 'func', 'method'], 'a': 1}, {'q': 'Which method converts JSON text into a JavaScript value?', 'o': ['JSON.stringify()', 'JSON.parse()', 'JSON.decode()', 'JSON.read()'], 'a': 1}]}
EXTRA_MEDIUM_QB: Dict[str, List[Dict[str, Any]]] = {'Python': [{'q': 'What is printed?\nx = [1, 2]\nx += [3]\nprint(x)', 'o': ['[1, 2]', '[3]', '[1, 2, 3]', 'Error'], 'a': 2}, {'q': 'What is the result of `3 // 2` in Python?', 'o': ['1', '1.5', '2', '0'], 'a': 0}, {'q': 'Which expression creates a set containing 1, 2, and 3?', 'o': ['{1, 2, 3}', '[1, 2, 3]', '(1, 2, 3)', 'set(1, 2, 3)'], 'a': 0}, {'q': "What is printed?\nfor i in range(3):\n    print(i, end=' ')", 'o': ['1 2 3', '0 1 2', '0 1 2 3', '3 2 1'], 'a': 1}, {'q': 'Which list comprehension creates squares from 0 through 3?', 'o': ['[x*x for x in range(4)]', '[x^2 for x in 4]', 'square(x) for x in range(4)', '[x*x in range(4)]'], 'a': 0}, {'q': "What does `dict.get('x', 0)` return when 'x' is missing?", 'o': ['None only', '0', 'Error', 'False'], 'a': 1}, {'q': 'Which exception is raised by `1 / 0`?', 'o': ['ValueError', 'TypeError', 'ZeroDivisionError', 'ArithmeticErrorOnly'], 'a': 2}, {'q': 'What does `enumerate(items)` provide?', 'o': ['Only values', 'Index-value pairs', 'Only indexes', 'Sorted values'], 'a': 1}], 'C': [{'q': 'What is printed by `printf("%d", 7 % 3);`?', 'o': ['1', '2', '3', '4'], 'a': 0}, {'q': 'What does `*p` mean when p is an int pointer?', 'o': ['Address of p', 'Value pointed to by p', 'Size of p', 'Pointer type'], 'a': 1}, {'q': 'Which function compares two C strings?', 'o': ['strcompare()', 'strcmp()', 'compare()', 'stringcmp()'], 'a': 1}, {'q': 'What does `++i` do?', 'o': ['Uses i then increments it', 'Increments i before its value is used in the expression', 'Decrements i', 'Copies i'], 'a': 1}, {'q': 'Which declaration is a pointer to char?', 'o': ['char p;', 'char *p;', '*char p;', 'char &p;'], 'a': 1}, {'q': 'Which function copies one C string to another?', 'o': ['strcopy()', 'strcpy()', 'copystr()', 'string_copy()'], 'a': 1}, {'q': 'What does `break` do inside a loop?', 'o': ['Skips one iteration', 'Exits the loop', 'Restarts the loop', 'Ends the program always'], 'a': 1}, {'q': 'Which operator is used for logical NOT?', 'o': ['!', '~', 'not', '!='], 'a': 0}], 'C++': [{'q': 'What is printed by `std::cout << 10 / 3;` when both operands are int?', 'o': ['3', '3.33', '4', '0'], 'a': 0}, {'q': 'Which keyword can prevent a derived class from overriding a virtual method?', 'o': ['final', 'stop', 'sealed', 'const'], 'a': 0}, {'q': 'What does `std::vector<int> v(3);` create?', 'o': ['Three ints in a vector', 'Three vectors', 'A vector of size zero', 'A map'], 'a': 0}, {'q': 'Which operator is used with a pointer to access a member?', 'o': ['.', '->', '::', '*.'], 'a': 1}, {'q': 'What does `nullptr` represent?', 'o': ['A null pointer value', 'An empty string', 'Zero bytes of memory', 'A null object'], 'a': 0}, {'q': 'Which keyword is used to catch exceptions?', 'o': ['catch', 'except', 'rescue', 'handle'], 'a': 0}, {'q': 'What does `std::sort` require the range to provide?', 'o': ['Sortable elements and iterators', 'Only pointers', 'A database', 'A file'], 'a': 0}, {'q': 'Which container allows duplicate elements and keeps insertion order?', 'o': ['std::set', 'std::vector', 'std::map', 'std::unordered_set'], 'a': 1}], 'Java': [{'q': 'What is printed by `System.out.println(10 / 3);`?', 'o': ['3', '3.33', '4', '0'], 'a': 0}, {'q': 'Which collection does not allow duplicate elements?', 'o': ['List', 'Set', 'Map', 'Queue'], 'a': 1}, {'q': 'What does `Integer.parseInt("42")` return?', 'o': ['String 42', 'int 42', 'Integer object only', 'double 42'], 'a': 1}, {'q': 'Which keyword refers to the current object?', 'o': ['self', 'this', 'current', 'me'], 'a': 1}, {'q': 'What is the purpose of `static`?', 'o': ['Associates a member with the class rather than each instance', 'Makes a value immutable', 'Makes code private', 'Creates a thread'], 'a': 0}, {'q': 'Which collection preserves insertion order and allows duplicates?', 'o': ['HashSet', 'ArrayList', 'HashMap', 'TreeSet'], 'a': 1}, {'q': 'What happens when an unhandled exception reaches the top of a thread?', 'o': ['It is ignored', 'The thread terminates and an error is reported', 'The JVM always restarts', 'The exception becomes a variable'], 'a': 1}, {'q': 'Which keyword declares a method that may be overridden?', 'o': ['virtual', 'Java methods are overridable by default unless restricted', 'override', 'dynamic'], 'a': 1}], 'JavaScript': [{'q': "What is the result of `2 + '3'`?", 'o': ['5', "'23'", "'6'", 'Error'], 'a': 1}, {'q': 'What does `Array.isArray([])` return?', 'o': ['true', 'false', 'array', 'object'], 'a': 0}, {'q': 'Which method finds the first array element matching a test?', 'o': ['find()', 'filter()', 'search()', 'match()'], 'a': 0}, {'q': 'What does `let x = 5; x += 2;` make x?', 'o': ['5', '7', '10', '52'], 'a': 1}, {'q': 'What does `Object.keys({a:1,b:2})` return?', 'o': ["['a','b']", '[1,2]', '{a,b}', '2'], 'a': 0}, {'q': 'Which statement about `const obj = {a: 1}` is correct?', 'o': ['The binding cannot be reassigned, but object properties can be changed', 'The object is deeply immutable', 'The object cannot be read', 'const makes every property private'], 'a': 0}, {'q': 'What does `setTimeout(fn, 0)` generally do?', 'o': ['Runs fn before the current stack finishes', 'Queues fn for a later turn after current synchronous work', 'Runs immediately', 'Blocks the browser'], 'a': 1}, {'q': 'Which method tests whether at least one array element passes a predicate?', 'o': ['every()', 'some()', 'any()', 'exists()'], 'a': 1}]}

def difficulty_bank(language: str, difficulty: str) -> List[Dict[str, Any]]:
    """Return the static 20-question bank for the selected difficulty."""
    base = [dict(q=x["q"], o=list(x["o"]), a=int(x["a"]))
            for x in QB.get(language, QB["Python"])]
    if difficulty == "Easy":
        base += [dict(q=x["q"], o=list(x["o"]), a=int(x["a"]))
                 for x in EXTRA_EASY_QB.get(language, [])]
    elif difficulty == "Medium":
        base += [dict(q=x["q"], o=list(x["o"]), a=int(x["a"]))
                 for x in EXTRA_MEDIUM_QB.get(language, [])]
    elif difficulty == "Advance":
        return [dict(q=x["q"], o=list(x["o"]), a=int(x["a"]))
                for x in ADVANCED_QB.get(language, [])]
    return base

SAMPLE_GEN = {
"Python": "def is_prime(num):\n    if num <= 1:\n        return False\n    for i in range(2, int(num ** 0.5) + 1):\n        if num % i == 0:\n            return False\n    return True\n\nnum = int(input('Enter a number: '))\nprint(f'{num} is prime' if is_prime(num) else f'{num} is not prime')",
"C": "#include <stdio.h>\nint is_prime(int n){\n    if(n<=1) return 0;\n    for(int i=2;i*i<=n;i++) if(n%i==0) return 0;\n    return 1;\n}\nint main(){\n    int n; printf(\"Enter a number: \"); scanf(\"%d\",&n);\n    printf(is_prime(n)?\"%d is prime\\n\":\"%d is not prime\\n\", n);\n    return 0;\n}",
"C++": "#include <iostream>\nbool isPrime(int n){\n    if(n<=1) return false;\n    for(int i=2;i*i<=n;i++) if(n%i==0) return false;\n    return true;\n}\nint main(){\n    int n; std::cout<<\"Enter a number: \"; std::cin>>n;\n    std::cout<<(isPrime(n)?\"Prime\":\"Not prime\")<<std::endl;\n}",
"Java": "import java.util.Scanner;\npublic class Main {\n    static boolean isPrime(int n){\n        if(n<=1) return false;\n        for(int i=2;i*i<=n;i++) if(n%i==0) return false;\n        return true;\n    }\n    public static void main(String[] args){\n        Scanner s=new Scanner(System.in);\n        int n=s.nextInt();\n        System.out.println(isPrime(n)?\"Prime\":\"Not prime\");\n    }\n}",
"JavaScript": "function isPrime(n){\n    if(n<=1) return false;\n    for(let i=2;i*i<=n;i++) if(n%i===0) return false;\n    return true;\n}\nconst n = parseInt(prompt('Enter a number: '));\nconsole.log(isPrime(n) ? `${n} is prime` : `${n} is not prime`);",
}
DEFAULT_RESOURCES = [
("Python Official Docs", "https://docs.python.org/3", "Python"),
("W3Schools Python",     "https://www.w3schools.com/python", "Python"),
("Programiz C Tutorial", "https://www.programiz.com/c-programming", "C"),
("C++ Reference",        "https://en.cppreference.com", "C++"),
("Oracle Java Tutorial", "https://docs.oracle.com/javase/tutorial/", "Java"),
("MDN JavaScript",       "https://developer.mozilla.org/en-US/docs/Web/JavaScript", "JavaScript"),
("freeCodeCamp",         "https://www.freecodecamp.org", "General"),
("Hugging Face Models",  "https://huggingface.co/models", "AI"),
]
# ----------------------------- ADVANCED QUIZ BANK -----------------------------
ADVANCED_QB: Dict[str, List[Dict[str, Any]]] = {
"Python": [
dict(q="What is printed?\ndef f(x, acc=[]):\n    acc.append(x)\n    return acc\nprint(f(1), f(2))", o=["[1] [2]", "[1] [1, 2]", "[1, 2] [1, 2]", "[1, 2] [2]"], a=1),
dict(q="What is the result?\n[x for x in range(10) if x % 2 == 0 and x > 4]", o=["[0, 2, 4]", "[4, 6, 8]", "[6, 8]", "[2, 4, 6, 8]"], a=2),
dict(q="Which statement about Python generators is correct?", o=["They store every generated value immediately", "They evaluate values lazily when requested", "They can only generate integers", "They always return a list"], a=1),
dict(q="What does yield do inside a Python function?", o=["Terminates the program", "Turns the function into a generator and produces a value", "Creates a global variable", "Raises an exception automatically"], a=1),
dict(q="What is printed?\nclass A:\n    x = 10\na = A()\na.x = 20\nprint(A.x, a.x)", o=["10 10", "20 20", "10 20", "20 10"], a=2),
dict(q="Which method customizes + for a user-defined Python class?", o=["__add__", "__plus__", "__sum__", "__concat__"], a=0),
dict(q="What is printed?\ntry:\n    1 / 0\nexcept ZeroDivisionError:\n    print('A')\nfinally:\n    print('B')", o=["A only", "B only", "A then B", "Nothing"], a=2),
dict(q="Which data structure provides average O(1) membership testing for keys?", o=["list", "tuple", "dictionary", "string"], a=2),
dict(q="What does @property allow you to do?", o=["Run a method using attribute-style access", "Make every attribute public", "Convert a class into a module", "Prevent inheritance"], a=0),
dict(q="What is the value of result?\nresult = {x: x*x for x in range(3)}", o=["[0, 1, 4]", "{0: 0, 1: 1, 2: 4}", "{1: 1, 2: 4}", "{0, 1, 4}"], a=1),
dict(q="Which statement about shallow copies is correct?", o=["Nested mutable objects are always copied recursively", "The outer container is copied but nested referenced objects may be shared", "Shallow copies are immutable", "Shallow copies can only be made from tuples"], a=1),
dict(q="What does is test in Python?", o=["Value equality only", "Object identity", "Type equality only", "Hash equality"], a=1),
dict(q="What is printed?\nx = [1, 2, 3]\ny = x\nz = x.copy()\ny.append(4)\nprint(len(x), len(z))", o=["3 3", "4 4", "4 3", "3 4"], a=2),
dict(q="Which keyword is used to catch an exception after a try block?", o=["catch", "except", "error", "rescue"], a=1),
dict(q="What is the main purpose of a context manager used with with?", o=["Automatic resource setup and cleanup", "Faster arithmetic operations", "Creating database tables only", "Disabling exceptions"], a=0),
dict(q="What is printed?\nnums = [1, 2, 3, 4]\nprint(list(map(lambda x: x * 2, filter(lambda x: x % 2 == 0, nums))))", o=["[2, 4]", "[4, 8]", "[1, 3]", "[2, 6, 8]"], a=1),
dict(q="Which complexity best describes binary search on a sorted list when random access is available?", o=["O(1)", "O(log n)", "O(n)", "O(n²)"], a=1),
dict(q="What is the result of bool([])?", o=["True", "False", "None", "Error"], a=1),
dict(q="Which statement about decorators is correct?", o=["They can wrap and modify callable behavior", "They only work with classes", "They are comments evaluated by the compiler", "They always execute only at program exit"], a=0),
dict(q="What is printed?\ns = {1, 2, 2, 3}\nprint(len(s))", o=["2", "3", "4", "Error"], a=1),
],
"C": [
dict(q="What does int *p declare in C?", o=["An integer variable", "A pointer to int", "An array of int", "A function returning int"], a=1),
dict(q="What is the purpose of const in const int x = 5;?", o=["It makes x a compile-time macro", "It prevents modification through that declaration", "It makes x global", "It allocates x dynamically"], a=1),
dict(q="Which function allocates dynamic memory in C?", o=["alloc()", "malloc()", "new()", "create()"], a=1),
dict(q="Which function releases memory allocated by malloc()?", o=["delete()", "remove()", "free()", "release()"], a=2),
dict(q="What does a NULL pointer represent?", o=["A pointer to integer zero storage", "A pointer that does not point to a valid object/function", "A pointer to the first array element", "A pointer containing random bytes"], a=1),
dict(q="What is the purpose of static for a local variable?", o=["It becomes a constant", "Its value persists between function calls", "It is stored only in a register", "It becomes dynamically allocated"], a=1),
dict(q="Which operator obtains the address of a variable?", o=["*", "&", "->", "%"], a=1),
dict(q="Which operator dereferences a pointer?", o=["&", "*", "#", "@"], a=1),
dict(q="What does sizeof(char) return in C?", o=["0", "1", "Usually 2", "Depends on the compiler and may be 0"], a=1),
dict(q="Which header declares malloc() and free()?", o=["<stdio.h>", "<stdlib.h>", "<string.h>", "<memory.h>"], a=1),
dict(q="What is the result of 5 / 2 when both operands are int?", o=["2", "2.5", "3", "1"], a=0),
dict(q="Which storage duration applies to a local automatic variable?", o=["Static", "Automatic", "Dynamic", "External"], a=1),
dict(q="What does realloc() primarily do?", o=["Changes the size of an allocated memory block", "Initializes a file", "Compiles source code", "Deletes a pointer variable"], a=0),
dict(q="How do you access a structure member through a structure pointer p?", o=["p.member", "p->member", "*p.member", "&p.member"], a=1),
dict(q="What does a function prototype provide?", o=["Only the function body", "The function's interface such as return type and parameter types", "A dynamically allocated stack", "A replacement for the linker"], a=1),
dict(q="Which declaration creates an array of 10 integers?", o=["int a(10);", "int a[10];", "array int a[10];", "int[10] a;"], a=1),
dict(q="What is the main risk of writing beyond the bounds of a C array?", o=["Automatic resizing", "Undefined behavior", "Guaranteed exception", "Compilation into a larger array"], a=1),
dict(q="Which preprocessor directive is commonly used to prevent a header from being included multiple times?", o=["#repeat", "#ifndef", "#include_once", "#guard"], a=1),
dict(q="What does strcmp() return when two strings are equal?", o=["-1", "0", "1", "The string length"], a=1),
dict(q="Which keyword is used to define an enumeration type?", o=["enum", "enumerate", "choice", "variant"], a=0),
],
"C++": [
dict(q="Which feature allows one interface to represent different implementations?", o=["Encapsulation", "Polymorphism", "Compilation", "Tokenization"], a=1),
dict(q="What is RAII mainly associated with in C++?", o=["Resource lifetime tied to object lifetime", "Runtime array indexing", "Automatic source formatting", "Network packet routing"], a=0),
dict(q="Which smart pointer provides exclusive ownership?", o=["shared_ptr", "unique_ptr", "weak_ptr", "auto_ptr only"], a=1),
dict(q="Which smart pointer is designed to avoid increasing shared ownership count?", o=["unique_ptr", "shared_ptr", "weak_ptr", "raw_ptr"], a=2),
dict(q="What is function overloading?", o=["Same function name with different parameter lists", "Replacing a function at runtime only", "Calling a function recursively", "Making a function private"], a=0),
dict(q="Which keyword enables runtime polymorphism through a member function?", o=["virtual", "dynamic", "runtime", "override_only"], a=0),
dict(q="What does override help the compiler verify?", o=["A function overrides a virtual base-class function", "A variable is constant", "A class is final", "A pointer is null"], a=0),
dict(q="What is the purpose of a destructor?", o=["Initialize an object", "Perform cleanup when an object is destroyed", "Allocate stack memory", "Overload operators automatically"], a=1),
dict(q="Which container provides contiguous dynamic storage?", o=["std::vector", "std::list", "std::map", "std::set"], a=0),
dict(q="Which container stores unique sorted keys?", o=["std::vector", "std::map", "std::unordered_map", "std::list"], a=1),
dict(q="What is template programming primarily used for?", o=["Generic code over types/values", "Replacing the linker", "Creating comments", "Disabling compilation"], a=0),
dict(q="Which cast is intended for checked downcasting in a polymorphic hierarchy?", o=["static_cast", "dynamic_cast", "const_cast", "reinterpret_cast"], a=1),
dict(q="What does const after a member function declaration mean?", o=["The object state cannot be modified through that member function", "The return type is constant", "The function cannot be overloaded", "The class cannot be inherited"], a=0),
dict(q="What is normally O(log n) for std::map?", o=["Key lookup", "Appending to vector", "Accessing vector[0]", "Reading a string literal"], a=0),
dict(q="What is move semantics primarily intended to reduce?", o=["Unnecessary copying of resources", "Compilation errors", "Function overloading", "Header inclusion"], a=0),
dict(q="What does std::move actually do?", o=["Immediately moves bytes between objects", "Casts an expression to an rvalue reference category", "Deletes the source object", "Allocates heap memory"], a=1),
dict(q="Which access specifier makes class members inaccessible to derived classes unless otherwise exposed?", o=["public", "protected", "private", "global"], a=2),
dict(q="What is a pure virtual function commonly written with?", o=["= 0", "== 0", "pure", "virtual 0"], a=0),
dict(q="Which container is optimized for average constant-time hash lookup?", o=["std::unordered_map", "std::map", "std::list", "std::deque"], a=0),
dict(q="What is the purpose of a copy constructor?", o=["Construct an object from another object of the same type", "Destroy an object", "Allocate only arrays", "Convert every type to string"], a=0),
],
"Java": [
dict(q="Which Java collection stores key-value mappings?", o=["List", "Set", "Map", "Queue"], a=2),
dict(q="What is method overriding?", o=["A subclass provides a new implementation of an inherited method", "Two methods share a name with different parameters", "A method is made static", "A method is deleted"], a=0),
dict(q="What is method overloading?", o=["Same method name with different parameter lists", "Replacing a superclass object", "Changing a variable at runtime", "Removing inheritance"], a=0),
dict(q="Which keyword prevents a class from being subclassed?", o=["static", "final", "sealed_only", "private"], a=1),
dict(q="Which interface is the root collection abstraction for lists, sets, and queues?", o=["Collection", "Map", "IterableOnly", "ObjectList"], a=0),
dict(q="What is the purpose of try-with-resources?", o=["Automatically close resources implementing AutoCloseable", "Run threads faster", "Disable exceptions", "Create generic classes"], a=0),
dict(q="Which exception is unchecked?", o=["IOException", "SQLException", "NullPointerException", "ClassNotFoundException"], a=2),
dict(q="What does synchronized primarily provide?", o=["Mutual exclusion and memory-visibility guarantees for synchronized regions", "Faster compilation", "Automatic serialization", "Database transactions"], a=0),
dict(q="Which Java type is immutable?", o=["String", "StringBuilder", "ArrayList", "HashMap"], a=0),
dict(q="What does StringBuilder provide compared with repeated String concatenation?", o=["A mutable sequence for efficient modifications", "A synchronized network socket", "A primitive numeric type", "A garbage collector"], a=0),
dict(q="Which interface represents a task that returns a result and may throw an exception?", o=["Runnable", "Callable", "Thread", "ExecutorOnly"], a=1),
dict(q="Which collection is appropriate for unique elements without requiring sorted order?", o=["HashSet", "ArrayList", "LinkedList", "Vector"], a=0),
dict(q="What does Java garbage collection primarily reclaim?", o=["Unreachable objects", "All static variables", "Source files", "CPU registers"], a=0),
dict(q="Which keyword explicitly invokes a superclass constructor or member?", o=["parent", "base", "super", "extends"], a=2),
dict(q="Which keyword refers to the current object?", o=["self", "this", "current", "object"], a=1),
dict(q="What is an interface primarily used to define?", o=["A contract of methods and constants", "Only private fields", "A database schema", "A thread scheduler"], a=0),
dict(q="Which stream operation transforms each element into another value?", o=["filter", "map", "reduce", "collect"], a=1),
dict(q="Which stream operation keeps elements satisfying a predicate?", o=["map", "filter", "sort", "join"], a=1),
dict(q="What is the main benefit of generics such as List<String>?", o=["Compile-time type safety", "Automatic database storage", "Faster CPU instructions", "Removal of all runtime exceptions"], a=0),
dict(q="Which keyword is used to explicitly throw an exception?", o=["throws", "throw", "raise", "except"], a=1),
],
"JavaScript": [
dict(q="What is the result of typeof null in JavaScript?", o=["null", "object", "undefined", "NullType"], a=1),
dict(q="What is the purpose of a Promise?", o=["Represent an eventual completion or failure of an asynchronous operation", "Create a CSS rule", "Declare a class only", "Store binary files"], a=0),
dict(q="Which keyword creates a block-scoped binding that can be reassigned?", o=["var", "let", "const", "static"], a=1),
dict(q="Which keyword creates a block-scoped binding that cannot be reassigned?", o=["var", "let", "const", "define"], a=2),
dict(q="What is a closure?", o=["A function retaining access to variables from its lexical scope", "A closed browser tab", "A completed Promise only", "A CSS selector"], a=0),
dict(q="What does === test?", o=["Loose equality", "Strict equality", "Assignment", "Object cloning"], a=1),
dict(q="What is printed?\nconst a = [1, 2];\nconst b = a;\nb.push(3);\nconsole.log(a.length);", o=["2", "3", "1", "Error"], a=1),
dict(q="Which method creates a new array containing elements that pass a test?", o=["map()", "filter()", "reduce()", "forEach()"], a=1),
dict(q="Which method transforms each array element into a new value?", o=["filter()", "map()", "find()", "some()"], a=1),
dict(q="Which method reduces an array to a single accumulated value?", o=["reduce()", "map()", "filter()", "every()"], a=0),
dict(q="What does the event loop coordinate?", o=["Synchronous stack work with queued asynchronous callbacks/jobs", "CSS compilation only", "Database indexing", "HTML validation only"], a=0),
dict(q="Which syntax is used for an async function?", o=["function async f()", "async function f()", "await function f()", "promise function f()"], a=1),
dict(q="Where can await normally be used?", o=["Inside an async function, with modern module-level exceptions", "Only inside a for loop", "Only inside a class", "Only inside a callback named wait"], a=0),
dict(q="What does destructuring allow?", o=["Extract values from arrays/objects into bindings", "Compile JavaScript to C", "Encrypt objects", "Create DOM nodes automatically"], a=0),
dict(q="What does the spread syntax ... commonly do with an iterable in an array literal?", o=["Expands its elements into the new array", "Deletes the iterable", "Sorts the array", "Converts it to JSON"], a=0),
dict(q="Which object is commonly used to represent key-value pairs with arbitrary keys?", o=["Map", "Array", "Promise", "Date"], a=0),
dict(q="What is the difference between null and undefined?", o=["They are exactly the same value", "null is an intentional empty value; undefined commonly means no assigned value", "undefined is always an object", "null can only exist in arrays"], a=1),
dict(q="What is hoisting best described as?", o=["The language's handling of certain declarations before execution reaches their textual position", "Moving every line to the top of a file", "CSS positioning", "Browser window movement"], a=0),
dict(q="Which API converts a JavaScript object to a JSON string?", o=["JSON.parse()", "JSON.stringify()", "JSON.encode()", "JSON.toText()"], a=1),
dict(q="Which API converts a JSON string into a JavaScript value?", o=["JSON.parse()", "JSON.stringify()", "JSON.decode()", "JSON.fromString()"], a=0),
],
}
# ----------------------------- CURRICULUM -----------------------------
CURRICULUM: Dict[str, List[Dict[str, Any]]] = {
"Python": [
dict(title="Getting Started — Print & Variables", video="kqtD5dpn9C8",
lesson="**You will learn**\n- `print()` shows output on screen\n- Variables store values: `name = \"Ada\"`\n- Data types: `int`, `float`, `str`, `bool`\n- f-strings combine text with values: `f\"Hi {name}\"`",
code="name = \"Mentor\"\nage = 2\nheight = 1.75\nis_robot = True\nprint(f\"Hello {name}! Age {age}, height {height}m\")\nprint(\"Robot?\", is_robot)",
quiz=[dict(q="Which function displays text on the screen?", o=["echo()","print()","show()","printf()"], a=1),
dict(q="What is the data type of 3.14?", o=["int","str","float","bool"], a=2),
dict(q="Which is a valid variable assignment?", o=["x == 5","x = 5","5 = x","var x := 5"], a=1)]),
dict(title="Control Flow — if/else & Loops", video="rfscVS0vtbw",
lesson="**You will learn**\n- `if / elif / else` make decisions\n- `for i in range(a, b)` loops from a to b-1\n- `while` loops while a condition is True\n- Indentation defines the block",
code="num = 7\nif num % 2 == 0:\n    print(\"even\")\nelse:\n    print(\"odd\")\n\nfor i in range(1, 6):\n    print(i, \"squared is\", i * i)",
quiz=[dict(q="Which keyword starts a loop that repeats a fixed number of times?", o=["while","for","repeat","loop"], a=1),
dict(q="range(3) produces which values?", o=["1,2,3","0,1,2","0,1,2,3","3"], a=1),
dict(q="The `else` block runs when…", o=["the condition is True","the condition is False","always","never"], a=1)]),
dict(title="Functions & Recursion", video="_uQrJ0TkZlc",
lesson="**You will learn**\n- `def name(params):` defines a function\n- `return` sends a value back to the caller\n- Recursion = a function calling itself with a **base case**",
code="def factorial(n):\n    if n == 0:\n        return 1\n    return n * factorial(n - 1)\n\nprint(\"5! =\", factorial(5))",
quiz=[dict(q="Which keyword defines a function in Python?", o=["def","function","fun","define"], a=0),
dict(q="The base case of the factorial function above is…", o=["n == 0","n == 1","n == 5","n < 0"], a=0),
dict(q="What does `return` do?", o=["prints a value","sends a value back to the caller","stops Python","defines a loop"], a=1)]),
dict(title="Object-Oriented Programming", video="ZDa-Z5JzLYM",
lesson="**You will learn**\n- `class` = blueprint for objects\n- `__init__` runs when an object is created\n- `self` refers to the current object",
code="class Robot:\n    def __init__(self, name):\n        self.name = name\n    def greet(self):\n        return f\"Beep boop, I am {self.name}!\"\n\nr = Robot(\"Qwen\")\nprint(r.greet())",
quiz=[dict(q="Which method initialises a new object?", o=["__start__","__init__","__new__","create"], a=1),
dict(q="`self` refers to…", o=["the class","the current object","a global variable","the parent class"], a=1)]),
],
"C": [
dict(title="Hello C — Structure & printf", video="KJgsSFOSQv0",
lesson="**You will learn**\n- Every C program starts in `main()`\n- `#include <stdio.h>` gives you `printf`\n- `return 0;` ends the program successfully",
code="#include <stdio.h>\nint main() {\n    printf(\"Hello, C!\\n\");\n    return 0;\n}",
quiz=[dict(q="Which header is needed for printf()?", o=["<stdio.h>","<conio.h>","<math.h>","<stdlib.h>"], a=0),
dict(q="Where does a C program start executing?", o=["start()","begin()","main()","run()"], a=2)]),
dict(title="Variables, Types & Format Specifiers", video="KJgsSFOSQv0",
lesson="**You will learn**\n- Types: `int`, `float`, `char`, `double`\n- `%d` prints int, `%f` prints float\n- `int` is usually 4 bytes on 64-bit systems",
code="#include <stdio.h>\nint main() {\n    int a = 6, b = 7;\n    float pi = 3.14f;\n    printf(\"%d + %d = %d\\n\", a, b, a + b);\n    printf(\"pi ~ %.2f\\n\", pi);\n    return 0;\n}",
quiz=[dict(q="Which format specifier prints an int?", o=["%f","%c","%d","%s"], a=2),
dict(q="Size of int on most 64-bit systems?", o=["2 bytes","4 bytes","8 bytes","1 byte"], a=1)]),
dict(title="Loops & Functions", video="KJgsSFOSQv0",
lesson="**You will learn**\n- `for (init; cond; step)` loops\n- Functions: `type name(params) { … return value; }`",
code="#include <stdio.h>\nint square(int x) { return x * x; }\nint main() {\n    for (int i = 1; i <= 5; i++)\n        printf(\"%d -> %d\\n\", i, square(i));\n    return 0;\n}",
quiz=[dict(q="In `for (i=1; i<=5; i++)`, the `i++` part is…", o=["initialisation","condition","update","return"], a=2),
dict(q="What does `square(4)` return?", o=["8","16","4","2"], a=1)]),
],
"C++": [
dict(title="Hello C++ — cout & Structure", video="vLnPwxZdW4Y",
lesson="**You will learn**\n- `#include <iostream>` gives `std::cout` / `std::cin`\n- `<<` streams values to the output\n- `std::endl` ends the line",
code="#include <iostream>\nint main() {\n    std::cout << \"Hello from C++\" << std::endl;\n    return 0;\n}",
quiz=[dict(q="Which header provides std::cout?", o=["<stdio.h>","<iostream>","<conio.h>","<ostream.h>"], a=1),
dict(q="Which operator sends text to cout?", o=[">>","<<","->","::"], a=1)]),
dict(title="Control Flow & Functions", video="vLnPwxZdW4Y",
lesson="**You will learn**\n- `if / else`, `for`, `while` work like C\n- Functions can be defined above `main`",
code="#include <iostream>\nbool isEven(int n) { return n % 2 == 0; }\nint main() {\n    for (int i = 1; i <= 4; i++) {\n        std::cout << i << (isEven(i) ? \" even\" : \" odd\") << std::endl;\n    }\n    return 0;\n}",
quiz=[dict(q="What does `isEven(3)` return?", o=["true","false","3","0"], a=1),
dict(q="Which feature allows function overloading?", o=["Encapsulation","Polymorphism","Inheritance","Abstraction"], a=1)]),
dict(title="Classes & Objects", video="vLnPwxZdW4Y",
lesson="**You will learn**\n- `class` bundles data + methods\n- Objects are instances of a class\n- `public:` members are accessible from outside",
code="#include <iostream>\nclass Robot {\npublic:\n    std::string name;\n    void greet() { std::cout << \"Hi, I am \" << name << std::endl; }\n};\nint main() {\n    Robot r; r.name = \"Qwen\"; r.greet();\n    return 0;\n}",
quiz=[dict(q="An object is…", o=["a class blueprint","an instance of a class","a function","a header file"], a=1),
dict(q="Which keyword makes class members accessible?", o=["private","open","public","extern"], a=2)]),
],
"Java": [
dict(title="Hello Java — class & main", video="eIrMbAQSU34",
lesson="**You will learn**\n- Everything lives inside a `class`\n- The JVM starts at `public static void main`\n- `System.out.println` prints a line",
code="public class Main {\n    public static void main(String[] args) {\n        System.out.println(\"Hello from Java\");\n    }\n}",
quiz=[dict(q="Entry point of a Java program?", o=["start()","main()","run()","init()"], a=1),
dict(q="Java code compiles into…", o=["Machine code","Bytecode","Assembly","HTML"], a=1)]),
dict(title="Variables & Control Flow", video="eIrMbAQSU34",
lesson="**You will learn**\n- Types: `int`, `double`, `String`, `boolean`\n- `if/else` and `for` loops like C",
code="public class Main {\n    public static void main(String[] args) {\n        int sum = 0;\n        for (int i = 1; i <= 10; i++) sum += i;\n        System.out.println(\"1..10 sum = \" + sum);\n    }\n}",
quiz=[dict(q="Which type stores text in Java?", o=["str","String","char[]","text"], a=1),
dict(q="What is printed? sum of 1..10 =", o=["45","50","55","100"], a=2)]),
dict(title="Methods & OOP Basics", video="eIrMbAQSU34",
lesson="**You will learn**\n- `class` + fields + methods\n- `new` creates objects\n- constructors initialise objects",
code="class Robot {\n    String name;\n    Robot(String n) { name = n; }\n    String greet() { return \"Hi, I am \" + name; }\n}\npublic class Main {\n    public static void main(String[] args) {\n        Robot r = new Robot(\"Qwen\");\n        System.out.println(r.greet());\n    }\n}",
quiz=[dict(q="Which keyword creates a class in Java?", o=["class","Class","cls","object"], a=0),
dict(q="Which keyword creates a new object?", o=["create","new","make","instance"], a=1)]),
],
"JavaScript": [
dict(title="JS Basics — Variables & console.log", video="W6NZfCO5SIk",
lesson="**You will learn**\n- `let` / `const` declare variables\n- `console.log()` prints to the console\n- Template literals: `` `Hi ${name}` ``",
code="const name = \"Mentor\";\nlet xp = 100;\nxp += 50;\nconsole.log(`Hello ${name}! XP: ${xp}`);",
quiz=[dict(q="Which keyword declares a block-scoped variable?", o=["var","let","static","dim"], a=1),
dict(q="Which symbol starts a template literal?", o=["'","\"","`","~"], a=2)]),
dict(title="Functions & Loops", video="PkZNo7MFNFg",
lesson="**You will learn**\n- `function name() {}` and arrow functions\n- `for` loops, `if/else`",
code="function square(x) { return x * x; }\nfor (let i = 1; i <= 5; i++) {\n    console.log(`${i} -> ${square(i)}`);\n}",
quiz=[dict(q="What does `square(3)` return?", o=["6","9","3","27"], a=1),
dict(q="`typeof []` prints…", o=["array","object","list","undefined"], a=1)]),
dict(title="DOM Basics (web pages)", video="PkZNo7MFNFg",
lesson="**You will learn**\n- The DOM is the page structure as objects\n- `document.querySelector` selects elements\n- Events like `click` make pages interactive",
code="// In a browser this changes the page title\n// document.querySelector(\"h1\").textContent = \"AI Mentor\";\nconsole.log(\"DOM = Document Object Model\");",
quiz=[dict(q="DOM stands for…", o=["Document Object Model","Data Object Mode","Document Order Map","Display Object Model"], a=0),
dict(q="Which method selects one element?", o=["document.getElement()","document.querySelector()","document.find()","document.select()"], a=1)]),
],
}
# ----------------------------- ERROR KNOWLEDGE BASE -----------------------------
ERROR_FIXES = [
dict(key="SyntaxError", name="SyntaxError: invalid syntax",
answer="** SyntaxError — invalid syntax**\n**Cause:** a missing colon, bracket or quote, so the line can't be parsed.\n**Fixed code:**\n```python\n# ❌ Wrong — missing colon\nif x == 5\n    print(x)\n# ✅ Fixed\nif x == 5:\n    print(x)\n```\n💡 Check the line the traceback points at **and the line before it**."),
dict(key="IndentationError", name="IndentationError",
answer="**🐞 IndentationError**\n**Cause:** blocks must be indented consistently (4 spaces).\n**Fixed code:**\n```python\n# ❌ Wrong\nif True:\nprint(\"hi\")\n# ✅ Fixed\nif True:\n    print(\"hi\")\n```"),
dict(key="NameError", name="NameError: name … not defined",
answer="**🐞 NameError — name not defined**\n**Cause:** using a variable before creating it, or a spelling mistake.\n**Fixed code:**\n```python\n# ❌ Wrong\nprint(total)      # used before it exists\ntotal = 0\n# ✅ Fixed — define first, check spelling\ntotal = 0\nprint(total)\n```"),
dict(key="TypeError", name="TypeError (str + int etc.)",
answer="** TypeError — mixing types**\n**Cause:** e.g. adding a string and a number. `input()` always returns a **str**.\n**Fixed code:**\n```python\n# ❌ Wrong\nage = input(\"Age: \")\nprint(\"Next year: \" + age + 1)\n# ✅ Fixed — convert types\nage = int(input(\"Age: \"))\nprint(\"Next year:\", age + 1)\n```"),
dict(key="ValueError", name="ValueError: invalid literal for int()",
answer="**🐞 ValueError — bad conversion**\n**Cause:** `int(\"abc\")` fails when the user types non-numeric text.\n**Fixed code:**\n```python\n# ✅ Fixed — validate input\nwhile True:\n    try:\n        n = int(input(\"Enter a number: \"))\n        break\n    except ValueError:\n        print(\"Please type digits only!\")\nprint(\"You entered\", n)\n```"),
dict(key="IndexError", name="IndexError: list index out of range",
answer="**🐞 IndexError — list index out of range**\n**Cause:** accessing `items[i]` where `i >= len(items)` (lists start at 0!).\n**Fixed code:**\n```python\nitems = [\"a\", \"b\", \"c\"]\n# ❌ Wrong: items[3]\n# ✅ Fixed — check the length first\ni = 3\nif i < len(items):\n    print(items[i])\nelse:\n    print(\"index too big — last item:\", items[-1])\n```"),
dict(key="KeyError", name="KeyError",
answer="**🐞 KeyError — missing dictionary key**\n**Fixed code:**\n```python\nuser = {\"name\": \"Lilo\"}\n#  Wrong: user[\"age\"]\n# ✅ Fixed — use .get() with a default\nprint(user.get(\"age\", 0))\n```"),
dict(key="ZeroDivisionError", name="ZeroDivisionError",
answer="** ZeroDivisionError — division by 0**\n**Fixed code:**\n```python\na, b = 10, 0\n# ✅ Fixed — guard the division\nif b != 0:\n    print(a / b)\nelse:\n    print(\"Cannot divide by zero\")\n```"),
dict(key="ModuleNotFoundError", name="ModuleNotFoundError / ImportError",
answer="** ModuleNotFoundError — package not installed**\n**Fix (terminal, not Python):**\n```bash\npip install package_name\n# or\npython -m pip install package_name\n```\n💡 Make sure you installed it in the **same environment** that runs your app (`streamlit run` terminal)."),
]
ss = st.session_state
# ----------------------------- DATABASE -----------------------------
def q(sql: str, args: tuple = (), fetch: bool = False) -> Optional[List[Dict]]:
    try:
        conn = sqlite3.connect(DB)
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql, args)
        conn.commit()
        rows = [dict(r) for r in cur.fetchall()] if fetch else None
        conn.close()
        return rows
    except Exception as e:
        st.warning(f"DB warning: {e}")
        return None

def db_init():
    conn = sqlite3.connect(DB)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT, email TEXT UNIQUE, password TEXT, role TEXT DEFAULT 'student',
    language TEXT DEFAULT 'Python', created_at TEXT);
    CREATE TABLE IF NOT EXISTS quiz_results(id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER, user_name TEXT, title TEXT, score INTEGER, total INTEGER,
    accuracy REAL, xp INTEGER, date TEXT);
    CREATE TABLE IF NOT EXISTS certificates(id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER, user_name TEXT, course TEXT, accuracy REAL, date TEXT);
    CREATE TABLE IF NOT EXISTS resources(id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT, url TEXT, category TEXT, added_by TEXT);
    CREATE TABLE IF NOT EXISTS unit_progress(id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER, language TEXT, unit_idx INTEGER, accuracy REAL, date TEXT);
    CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT, message TEXT, target_lang TEXT DEFAULT 'General', created_at TEXT);
    CREATE TABLE IF NOT EXISTS agent_runs(id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER, user_name TEXT, goal TEXT, language TEXT, iterations INTEGER,
    success INTEGER DEFAULT 0, final_code TEXT, final_output TEXT, date TEXT);
    """)
    def ensure(table: str, cols: List[Tuple[str, str]]):
        have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        for col, ddl in cols:
            if col not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    ensure("users", [("role","TEXT DEFAULT 'student'"), ("language","TEXT DEFAULT 'Python'"), ("created_at","TEXT")])
    ensure("quiz_results", [("user_name","TEXT"), ("accuracy","REAL DEFAULT 0"), ("xp","INTEGER DEFAULT 0"), ("date","TEXT")])
    ensure("certificates", [
        ("accuracy","REAL DEFAULT 0"),
        ("date","TEXT"),
        ("cert_type","TEXT DEFAULT 'unit'"),
        ("difficulty","TEXT DEFAULT ''"),
        ("unit_idx","INTEGER"),
        ("language","TEXT DEFAULT 'Python'")
    ])
    ensure("resources", [("category","TEXT DEFAULT 'General'"), ("added_by","TEXT DEFAULT 'system'")])
    if not conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0]:
        conn.executemany("INSERT INTO resources(title,url,category,added_by) VALUES(?,?,?,?)",
        [(*r, "system") for r in DEFAULT_RESOURCES])
    admin_exists = conn.execute("SELECT COUNT(*) FROM users WHERE email=?", (ADMIN_NAME,)).fetchone()[0]
    if not admin_exists:
        conn.execute("INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)",
        (ADMIN_NAME, ADMIN_NAME, ADMIN_PASS, "admin", datetime.now().isoformat()))
    conn.commit()
    conn.close()

def user_stats(uid: int) -> Dict[str, Any]:
    rows = q("SELECT * FROM quiz_results WHERE user_id=? ORDER BY id", (uid,), True) or []
    correct = sum(r["score"] for r in rows)
    total = sum(r["total"] for r in rows)
    days = sorted({r["date"][:10] for r in rows if r.get("date")}, reverse=True)
    streak = 0
    if days:
        first_day = datetime.fromisoformat(days[0]).date()
        if (date.today() - first_day).days <= 1:
            expected = None
            for dstr in days:
                d = datetime.fromisoformat(dstr).date()
                if expected is None or d == expected:
                    streak += 1
                    expected = d - timedelta(days=1)
                else:
                    break
    skills: Dict[str, float] = {}
    for r in rows:
        lang = r["title"].replace(" Basics","").split(" — ")[0].strip() or "General"
        skills[lang] = max(skills.get(lang, 0), r["accuracy"])
    return dict(
        quizzes=len(rows),
        correct=correct,
        total=total,
        accuracy=round(100 * correct / total) if total else 0,
        xp=sum(r["xp"] for r in rows),
        streak=streak,
        history=[r["accuracy"] for r in rows],
        skills=skills,
    )

def unit_done_map(uid: int, lang: str) -> Dict[int, float]:
    rows = q("SELECT unit_idx, accuracy FROM unit_progress WHERE user_id=? AND language=?",
    (uid, lang), True) or []
    return {r["unit_idx"]: r["accuracy"] for r in rows}

# ----------------------------- AGENTIC AI (AUTONOMOUS CODING AGENT) -----------------------------
def save_agent_run(uid: int, name: str, goal: str, language: str, iterations: int,
                    success: bool, final_code: str, final_output: str) -> None:
    """Persist one autonomous agent run for history / progress / admin visibility."""
    q(
        "INSERT INTO agent_runs(user_id,user_name,goal,language,iterations,success,final_code,final_output,date) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (uid, name, goal, language, iterations, 1 if success else 0, final_code, final_output,
         datetime.now().isoformat()),
    )

def get_agent_runs(uid: Optional[int] = None, limit: int = 50) -> List[Dict[str, Any]]:
    """Fetch past agent runs — a single user's history, or every run for admins."""
    if uid is not None:
        return q("SELECT * FROM agent_runs WHERE user_id=? ORDER BY id DESC LIMIT ?", (uid, limit), True) or []
    return q("SELECT * FROM agent_runs ORDER BY id DESC LIMIT ?", (limit,), True) or []

def agent_stats() -> Dict[str, Any]:
    """Aggregate stats for the Agentic AI module, used on the About / Admin dashboards."""
    rows = q("SELECT * FROM agent_runs", (), True) or []
    total = len(rows)
    success = sum(1 for r in rows if r.get("success"))
    return {
        "total_runs": total,
        "success_runs": success,
        "success_rate": round(100 * success / total) if total else 0,
    }

def agent_plan(goal: str, language: str) -> str:
    """Step 1 — PLAN. The agent breaks the goal into short numbered steps before writing code."""
    prompt = (
        f"You are an autonomous coding agent. Before writing any code, break the task below "
        f"into 3 to 5 short numbered planning steps for {language}.\n"
        f"Task:\n{goal}\n"
        "Return ONLY the numbered plan. No code, no extra commentary."
    )
    plan = ai_call("general", prompt, mt=300)
    return clean_agent_text(plan) or (
        "1. Understand the task\n2. Write the initial code\n3. Run it\n"
        "4. Fix any errors found\n5. Deliver the final working code"
    )

def _strip_non_code(text: str) -> str:
    """Extract only source code while preserving indentation."""

    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")

    if not text.strip():
        return ""

    # Prefer fenced code blocks.
    match = re.search(
        r"```[ \t]*[A-Za-z0-9_+#./-]*[ \t]*\n(.*?)```",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    if match:
        code = match.group(1)

        # Remove only common indentation added to the complete fenced block.
        code_lines = code.splitlines()

        non_empty_lines = [
            line for line in code_lines
            if line.strip()
        ]

        if non_empty_lines:
            common_indent = min(
                len(line) - len(line.lstrip(" \t"))
                for line in non_empty_lines
            )

            if common_indent > 0:
                code_lines = [
                    line[common_indent:] if line.strip() else ""
                    for line in code_lines
                ]

        return "\n".join(code_lines).strip("\n")

    # Remove only the first prose wrapper, without affecting code indentation.
    text = re.sub(
        r"^\s*(?:here(?:'s| is)|sure|certainly|final code|corrected code|solution)\s*[:!-]?\s*",
        "",
        text,
        count=1,
        flags=re.IGNORECASE,
    )

    lines = []

    for raw_line in text.splitlines():
        # Preserve the original leading indentation.
        line = raw_line.rstrip()

        if not line.strip():
            if lines and lines[-1] != "":
                lines.append("")
            continue

        # Remove explanation headings only when they are not indented code.
        stripped_line = line.lstrip()

        if stripped_line.startswith(
            (
                "### ",
                "## ",
                "# Explanation",
                "Explanation:",
                "Plan:",
                "Checklist:",
                "Here is the corrected code:",
                "Here is the code:",
            )
        ):
            continue

        # Remove list markers while preserving existing indentation.
        line = re.sub(
            r"^(\s*)[-*•]\s+",
            r"\1",
            line,
        )

        # Remove inline backticks only.
        line = line.replace("```", "")

        if line.lstrip().startswith("`") and line.rstrip().endswith("`"):
            leading_spaces = line[: len(line) - len(line.lstrip())]
            content = line.strip()

            if content.startswith("`") and content.endswith("`"):
                content = content[1:-1]

            line = leading_spaces + content

        # Remove model explanations after an arrow.
        if "→" in line:
            line = line.split("→", 1)[0].rstrip()

        if line.strip():
            lines.append(line)

    # Remove blank lines at the beginning and end only.
    while lines and not lines[0].strip():
        lines.pop(0)

    while lines and not lines[-1].strip():
        lines.pop()

    return "\n".join(lines)


def _looks_like_code(text: str, language: str) -> bool:
    """Reject plans/explanations and accept likely source code."""
    t = (text or "").strip()
    if not t or "Let's debug" in t or "Checklist" in t or "defines a function" in t:
        return False
    markers = {
        "Python": ("def ", "import ", "from ", "print(", "if ", "for ", "while ", "class ", "input(", "=") ,
        "C": ("#include", "int main", "printf(", "scanf(", "return "),
        "C++": ("#include", "int main", "std::", "cout", "cin", "return "),
        "Java": ("public class", "class ", "public static void main", "System.out", "import "),
        "JavaScript": ("function ", "const ", "let ", "var ", "console.", "=>", "class "),
    }
    known_markers = markers.get(language)
    if known_markers is not None:
        return any(marker in t for marker in known_markers)
    # For other requested languages, accept plausible source output instead of
    # incorrectly rejecting it just because this app has no dedicated runner.
    lowered = t.lower()
    if lowered.startswith(("here is", "here's", "i cannot", "i can’t", "the code is")):
        return False
    return bool(t and len(t.splitlines()) >= 1 and not lowered.startswith("```"))

def agent_write_code(goal: str, language: str, plan: str) -> str:
    """Generate code once; avoid an extra slow general-model review request."""
    prompt = f"""You are an expert software engineer.

USER'S EXACT GOAL:
{goal}

LANGUAGE:
{language}

PLAN:
{plan}

Requirements:
- Solve the exact goal; do not substitute another example.
- Produce complete runnable source code with imports and entry point where needed.
- Use a simple, efficient implementation.
- Return source code only, without Markdown fences or explanations.
"""
    raw = ai_call("coder", prompt, mt=1200, raise_errors=True)
    candidate = _strip_non_code(raw)
    if not candidate or not _looks_like_code(candidate, language):
        raise RuntimeError(
            "The model did not return usable source code. Check the selected model and try again."
        )
    return candidate


def agent_fix_code(goal: str, language: str, code: str, error_output: str) -> str:
    """Fix the actual failed program and return complete source code only."""
    prompt = f"""You are an expert debugging programmer for {language}.
Task: {goal}

Original source code:
{code}

Actual compiler/runtime error:
{error_output}

Return ONLY the complete corrected executable source code.
No Markdown, code fences, explanations, plans, headings, bullets, arrows,
emojis, labels, or prose. Preserve the requested functionality.
"""
    fixed = _strip_non_code(ai_call("coder", prompt, mt=900, raise_errors=True))
    if _looks_like_code(fixed, language):
        return fixed
    return code

def clean_agent_text(text: str) -> str:
    return (text or "").strip()

def run_coding_agent(goal: str, language: str, max_iters: int = 2, stdin_text: str = "") -> Dict[str, Any]:
    """Low-latency agent: one generation, execute, then repair only actual failures."""
    trace: List[Dict[str, str]] = []
    plan = "Fast mode: generate directly, execute once, and repair only when execution reports an error."
    trace.append({"step": "plan", "title": "⚡ Fast mode", "detail": plan})

    prompt = f"""You are an expert coding assistant. Complete the user's exact task.

USER'S EXACT GOAL:
{goal}

REQUIRED LANGUAGE / FRAMEWORK:
{language}

Rules:
- Return complete source code for this exact task.
- Include imports and an entry point where appropriate.
- Prefer a simple, efficient implementation.
- Return source code only. No Markdown fences or explanations.
"""
    raw = ai_call("coder", prompt, mt=1200, raise_errors=True)
    code = _strip_non_code(raw)
    if not code or not _looks_like_code(code, language):
        raise RuntimeError(
            "The selected model returned an unusable code response. Check the model in Settings and retry."
        )
    trace.append({"step": "code", "title": "✍️ Code generated", "detail": code})

    runnable_languages = {"Python", "C", "C++", "Java", "JavaScript"}
    if language not in runnable_languages:
        final_output = (
            f"Code generated for {language}. This app has no configured runner for this language, "
            "so it was not executed automatically."
        )
        trace.append({"step": "done", "title": "📦 Code generated — runtime unavailable", "detail": final_output})
        return {"goal": goal, "language": language, "plan": plan, "final_code": code,
                "final_output": final_output, "success": False, "iterations": 0, "trace": trace}

    success = False
    final_output = ""
    repairs_allowed = max(0, min(int(max_iters), 3))
    execution_attempts = repairs_allowed + 1
    for attempt in range(1, execution_attempts + 1):
        out, err = run_code(code, language, stdin_text)
        has_error = bool(err and err.strip())
        trace.append({
            "step": f"run_{attempt}",
            "title": f"▶️ Run (attempt {attempt}/{execution_attempts})",
            "detail": f"Output:\n{out or '(no output)'}\n\nErrors:\n{err or '(none)'}",
        })
        if not has_error:
            success = True
            final_output = out
            break

        final_output = out or err
        if attempt <= repairs_allowed:
            code = agent_fix_code(goal, language, code, err)
            trace.append({"step": f"fix_{attempt}", "title": "🛠️ Fixed actual execution error", "detail": code})

    trace.append({
        "step": "done",
        "title": "✅ Run completed" if success else "⚠️ Needs manual review",
        "detail": f"Completed in {attempt} execution attempt(s).",
    })
    return {"goal": goal, "language": language, "plan": plan, "final_code": code,
            "final_output": final_output, "success": success, "iterations": attempt, "trace": trace}

# ----------------------------- STATE -----------------------------
def init_state():
    ss.setdefault("theme", "Old Theme")
    ss.setdefault("large_font", False)
    ss.setdefault("page", "splash")
    ss.setdefault("user", None)
    ss.setdefault("is_admin", False)
    ss.setdefault("mode", "demo")
    ss.setdefault("hf_token", "")
    ss.setdefault("ollama_url", OLLAMA_URL)
    ss.setdefault("ollama_model", OLLAMA_MODEL_DEFAULT)
    ss.setdefault("language", "Python")
    ss.setdefault("editor_code", EDITOR_SAMPLES["Python"])
    ss.setdefault("chat", [])
    ss.setdefault("quiz", None)
    ss.setdefault("stdin_input", "")
    ss.setdefault("edit_announcement_id", None)
    ss.setdefault("edit_user_id", None)
    ss.setdefault("agent_last_result", None)
    ss.setdefault("agent_max_iters", 2)

# ----------------------------- UI-MATCHING DATAFRAME & CHART FUNCTIONS -----------------------------
UI_CHART_COLORS = [
    "#6EA8FF",
    "#8F7CFF",
    "#B98CFF",
    "#78B7FF",
    "#D0A6FF",
]
UI_GRID = "rgba(255,255,255,0.14)"
UI_TEXT = "#FFFFFF"
UI_PLOT_BG = "rgba(11, 13, 24, 0.28)"

def _chart_columns(data, kwargs):
    y = kwargs.get("y")
    if isinstance(y, str):
        return [y]
    if isinstance(y, (list, tuple)):
        return list(y)
    if isinstance(data, pd.DataFrame):
        x = kwargs.get("x")
        cols = [
            c for c in data.columns
            if c != x and pd.api.types.is_numeric_dtype(data[c])
        ]
        return cols or list(data.columns[:1])
    return ["value"]

def _chart_source(data, kwargs):
    if not isinstance(data, pd.DataFrame):
        data = pd.DataFrame(data)
    x = kwargs.get("x")
    y = kwargs.get("y")
    if x is None:
        x_values = data.index.astype(str).tolist()
    else:
        x_values = data[x].astype(str).tolist()
    if y is None:
        y_cols = _chart_columns(data, kwargs)
    elif isinstance(y, str):
        y_cols = [y]
    else:
        y_cols = list(y)
    return data, x_values, y_cols

def _apply_plot_style(fig, height=CHART_HEIGHT, show_legend=False):
    fig.update_layout(
        height=height,
        autosize=True,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=UI_PLOT_BG,
        font=dict(
            family="Inter, Segoe UI, Arial, sans-serif",
            color=UI_TEXT,
            size=13,
        ),
        margin=dict(l=48, r=18, t=14, b=58),
        showlegend=show_legend,
        hoverlabel=dict(
            bgcolor="#2B2142",
            bordercolor="rgba(255,255,255,0.35)",
            font=dict(color="#FFFFFF", size=13),
        ),
        xaxis=dict(
            color=UI_TEXT,
            gridcolor=UI_GRID,
            zerolinecolor=UI_GRID,
            linecolor="rgba(255,255,255,0.20)",
            tickfont=dict(color="#FFFFFF", size=11),
            automargin=True,
        ),
        yaxis=dict(
            color=UI_TEXT,
            gridcolor=UI_GRID,
            zerolinecolor=UI_GRID,
            linecolor="rgba(255,255,255,0.20)",
            tickfont=dict(color="#FFFFFF", size=11),
            automargin=True,
        ),
    )
    fig.update_xaxes(showline=True)
    fig.update_yaxes(showline=False)
    return fig

def _plotly_container(fig, key=None):
    return st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "displayModeBar": False,
            "responsive": True,
            "scrollZoom": False,
        },
        key=key,
    )

def bg_dataframe(data, **kwargs):
    if data is None:
        df = pd.DataFrame()
    elif isinstance(data, pd.DataFrame):
        df = data.copy()
    else:
        df = pd.DataFrame(data)
    if df.empty:
        st.markdown(
            """
            <div class="ui-empty-table">
                <span>No records.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return
    height = kwargs.get("height", 420)
    height = max(180, int(height))
    def format_value(value):
        if pd.isna(value):
            return ""
        if isinstance(value, float):
            if value.is_integer():
                return str(int(value))
            return f"{value:.2f}".rstrip("0").rstrip(".")
        return str(value)
    headers = "".join(
        f"<th>{html.escape(str(col))}</th>"
        for col in df.columns
    )
    rows_html = []
    for _, row in df.iterrows():
        cells = "".join(
            f"<td>{html.escape(format_value(value))}</td>"
            for value in row.tolist()
        )
        rows_html.append(f"<tr>{cells}</tr>")
    table_html = f"""
    <div class="ui-dataframe-shell" style="--df-height:{height}px;">
        <div class="ui-dataframe-scroll">
            <table class="ui-dataframe">
                <thead><tr>{headers}</tr></thead>
                <tbody>{''.join(rows_html)}</tbody>
            </table>
        </div>
    </div>
    """
    st.markdown(table_html, unsafe_allow_html=True)

def bg_bar_chart(data, **kwargs):
    data, x_values, y_cols = _chart_source(data, kwargs)
    fig = go.Figure()
    for i, col in enumerate(y_cols):
        color = UI_CHART_COLORS[i % len(UI_CHART_COLORS)]
        fig.add_trace(
            go.Bar(
                x=x_values,
                y=data[col].tolist(),
                name=str(col),
                marker=dict(
                    color=color,
                    line=dict(
                        color="rgba(255,255,255,0.50)",
                        width=1,
                    ),
                ),
                opacity=0.95,
                hovertemplate=f"<b>%{{x}}</b><br>{html.escape(str(col))}: %{{y}}<extra></extra>",
            )
        )
    fig.update_layout(
        bargap=0.20,
        bargroupgap=0.08,
        hovermode="x unified",
    )
    _apply_plot_style(
        fig,
        height=kwargs.get("height", CHART_HEIGHT),
        show_legend=len(y_cols) > 1,
    )
    return _plotly_container(fig, key=kwargs.get("key"))

def bg_line_chart(data, **kwargs):
    data, x_values, y_cols = _chart_source(data, kwargs)
    fig = go.Figure()
    for i, col in enumerate(y_cols):
        color = UI_CHART_COLORS[i % len(UI_CHART_COLORS)]
        fig.add_trace(
            go.Scatter(
                x=x_values,
                y=data[col].tolist(),
                mode="lines+markers",
                name=str(col),
                line=dict(color=color, width=3),
                marker=dict(
                    color=color,
                    size=7,
                    line=dict(color="#FFFFFF", width=1),
                ),
                hovertemplate=f"<b>%{{x}}</b><br>{html.escape(str(col))}: %{{y}}<extra></extra>",
            )
        )
    _apply_plot_style(
        fig,
        height=kwargs.get("height", CHART_HEIGHT),
        show_legend=len(y_cols) > 1,
    )
    return _plotly_container(fig, key=kwargs.get("key"))

def bg_area_chart(data, **kwargs):
    data, x_values, y_cols = _chart_source(data, kwargs)
    fig = go.Figure()
    for i, col in enumerate(y_cols):
        color = UI_CHART_COLORS[i % len(UI_CHART_COLORS)]
        fig.add_trace(
            go.Scatter(
                x=x_values,
                y=data[col].tolist(),
                mode="lines",
                name=str(col),
                line=dict(color=color, width=3),
                fill="tozeroy",
                fillcolor="rgba(143,124,255,0.24)",
                hovertemplate=f"<b>%{{x}}</b><br>{html.escape(str(col))}: %{{y}}<extra></extra>",
            )
        )
    _apply_plot_style(
        fig,
        height=kwargs.get("height", CHART_HEIGHT),
        show_legend=len(y_cols) > 1,
    )
    return _plotly_container(fig, key=kwargs.get("key"))

def bg_matplotlib(fig, ax=None):
    fig.patch.set_facecolor("#33224D")
    axes = [ax] if ax is not None else fig.axes
    for axis in axes:
        axis.set_facecolor("#3B2A57")
        axis.tick_params(colors="#FFFFFF")
        axis.xaxis.label.set_color("#FFFFFF")
        axis.yaxis.label.set_color("#FFFFFF")
        axis.title.set_color("#FFFFFF")
        for spine in axis.spines.values():
            spine.set_color("#B98CFF")
        axis.grid(True, alpha=0.18)
    return st.pyplot(fig, use_container_width=True)

# ----------------------------- CSS (GLASSMORPHISM + LARGE PERFECT FONTS) -----------------------------
def css():
    st.markdown("""<style>
/* ---------- GLOBAL FONT BUMP & PERFECT POSITIONING ---------- */
html, body, [class*="css"] { font-size: 23px !important; }
/* ---------- BASE: Vibrant gradient background ---------- */
.stApp {
background: linear-gradient(135deg, #667eea 0%, #764ba2 40%, #f093fb 100%);
background-attachment: fixed;
background-size: cover;
}
.stApp::before {
content: "";
position: fixed;
inset: 0;
background:
radial-gradient(circle at 15% 20%, rgba(102,126,234,0.55) 0%, transparent 40%),
radial-gradient(circle at 85% 80%, rgba(240,147,251,0.45) 0%, transparent 40%),
radial-gradient(circle at 50% 50%, rgba(118,75,162,0.35) 0%, transparent 55%);
pointer-events: none;
z-index: 0;
}
.main .block-container {
position: relative;
z-index: 1;
padding-top: 3rem !important;
padding-bottom: 3rem !important;
max-width: 1200px !important;
}
/* ---------- TEXT: White on glass, large and readable ---------- */
.stMarkdown, .stMarkdown * {
color: #ffffff !important;
text-shadow: 0 1px 3px rgba(0,0,0,.2);
}
.stMarkdown p, .stMarkdown li {
font-size: 1.45rem !important;
line-height: 1.7 !important;
margin-bottom: 1rem !important;
}
.stMarkdown h1 { font-size: 2.8rem !important; font-weight: 800 !important; margin-bottom: 1.5rem !important; }
.stMarkdown h2 { font-size: 2.2rem !important; font-weight: 700 !important; margin-bottom: 1.2rem !important; }
.stMarkdown h3 { font-size: 2rem !important; font-weight: 600 !important; margin-bottom: 1rem !important; }
.stMarkdown h4 { font-size: 1.4rem !important; font-weight: 600 !important; }
.stCaption, p[data-testid="stCaptionContainer"],
p[data-testid="stCaptionContainer"] * {
color: rgba(255,255,255,.9) !important;
font-size: 1.1rem !important;
}
/* ---------- LABELS: bigger and clear ---------- */
label, div[data-testid="stWidgetLabel"],
div[data-testid="stWidgetLabel"] * {
color: #ffffff !important;
font-size: 1.2rem !important;
font-weight: 700 !important;
margin-bottom: 0.5rem !important;
}
/* ---------- GLASS INPUTS: Large and perfectly positioned ---------- */
.stTextInput>div>div>input, .stTextArea>div>div>textarea,
div[data-testid=stSelectbox] div[role=combobox],
div[data-testid="stNumberInput"] input,
div[data-testid="stChatInput"] textarea {
background: rgba(255,255,255,.15) !important;
backdrop-filter: blur(14px) saturate(180%) !important;
-webkit-backdrop-filter: blur(14px) saturate(180%) !important;
border: 2px solid rgba(255,255,255,.35) !important;
color:#ffffff !important;
border-radius:16px !important;
font-size: 1.35rem !important;
min-height: 60px !important;
padding: 14px 20px !important;
transition: all 0.3s ease !important;
}
.stTextInput>div>div>input:focus, .stTextArea>div>div>textarea:focus,
div[data-testid=stSelectbox] div[role=combobox]:focus {
border-color: rgba(255,255,255,.8) !important;
background: rgba(255,255,255,.25) !important;
box-shadow: 0 0 20px rgba(255,255,255,.2) !important;
}
.stTextInput>div>div>input::placeholder,
.stTextArea>div>div>textarea::placeholder {
color: rgba(255,255,255,.7) !important;
font-size: 1.1rem !important;
}
.stRadio label, .stCheckbox label {
font-size: 1.35rem !important;
color:#fff !important;
margin-left: 8px !important;
}
/* ---------- BUTTONS: EXTRA LARGE + GLASS + PERFECT ALIGNMENT ---------- */
.stButton>button {
background: rgba(255,255,255,.16) !important;
backdrop-filter: blur(14px) saturate(180%) !important;
-webkit-backdrop-filter: blur(14px) saturate(180%) !important;
border: 2px solid rgba(255,255,255,.4) !important;
color: #ffffff !important;
border-radius: 16px !important;
font-weight: 700 !important;
font-size: 1.7rem !important;
min-height: 76px !important;
padding: 18px 32px !important;
width: 100% !important;
box-shadow: 0 6px 20px rgba(31,38,135,.2);
transition: all .3s cubic-bezier(.25,.8,.25,1) !important;
display: flex !important;
align-items: center !important;
justify-content: center !important;
}
/* ---------- LARGE BUTTON TEXT / LANGUAGE LABELS ---------- */
/* Streamlit may place button labels inside nested Markdown containers,
   so style the button and all label text nodes directly. */
.stButton > button,
.stButton > button p,
.stButton > button span,
.stButton > button div[data-testid="stMarkdownContainer"],
.stButton > button div[data-testid="stMarkdownContainer"] p {
font-size: 1.7rem !important;
font-weight: 850 !important;
line-height: 1.25 !important;
}
.stButton > button {
min-height: 76px !important;
padding: 18px 28px !important;
}
.stButton>button:hover {
background: rgba(255,255,255,.3) !important;
border-color: rgba(255,255,255,.8) !important;
transform: translateY(-3px);
box-shadow: 0 12px 32px rgba(31,38,135,.35);
}
/* ---------- PRIMARY BUTTONS: Massive and prominent ---------- */
button[data-testid="stBaseButton-primary"],
button[kind="primary"],
div[data-testid="stFormSubmitButton"] button,
div[data-testid="stFormSubmitButton"] button[data-testid*="FormSubmit"] {
background: linear-gradient(135deg, rgba(138,180,255,.6), rgba(118,75,162,.5)) !important;
backdrop-filter: blur(14px) saturate(180%) !important;
-webkit-backdrop-filter: blur(14px) saturate(180%) !important;
border: 2px solid rgba(255,255,255,.7) !important;
color: #ffffff !important;
font-size: 1.85rem !important;
font-weight: 800 !important;
min-height: 82px !important;
padding: 18px 36px !important;
box-shadow: 0 10px 32px rgba(31,38,135,.4), inset 0 1px 0 rgba(255,255,255,.5) !important;
}
button[data-testid="stBaseButton-primary"]:hover,
button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] button:hover {
background: linear-gradient(135deg, rgba(160,200,255,.8), rgba(138,95,182,.6)) !important;
transform: translateY(-4px) scale(1.02);
box-shadow: 0 16px 40px rgba(31,38,135,.5), inset 0 1px 0 rgba(255,255,255,.6) !important;
}
/* ---------- SIDEBAR (LARGE NAV BUTTONS + PERFECT SPACING) ---------- */
section[data-testid=stSidebar] {
background: rgba(255,255,255,.1) !important;
backdrop-filter: blur(30px) saturate(180%) !important;
-webkit-backdrop-filter: blur(30px) saturate(180%) !important;
border-right: 2px solid rgba(255,255,255,.2) !important;
}
section[data-testid=stSidebar] .block-container {
padding-top: 2rem !important;
}
section[data-testid=stSidebar] h1, section[data-testid=stSidebar] h2 {
color: #ffffff !important; font-size: 2rem !important; font-weight: 900 !important;
text-shadow: 0 2px 6px rgba(0,0,0,.25);
text-align: center !important;
margin-bottom: 1.5rem !important;
}
section[data-testid=stSidebar] p, section[data-testid=stSidebar] span,
section[data-testid=stSidebar] label { color: #ffffff !important; font-size: 1.3rem !important; }
section[data-testid=stSidebar] div[data-testid=stVerticalBlock] {
min-height: 100vh !important; background: transparent !important;
}
section[data-testid=stSidebar] .stButton { width: 100% !important; margin-bottom: 16px !important; }
section[data-testid=stSidebar] .stButton > button {
width: 100% !important; min-height: 70px !important; font-size: 1.45rem !important;
font-weight: 700 !important; border-radius: 16px !important; display: flex !important;
align-items: center !important; justify-content: flex-start !important;
padding: 16px 24px !important; transition: all .3s cubic-bezier(.25,.8,.25,1) !important;
text-align: left !important;
background: rgba(255,255,255,.1) !important;
backdrop-filter: blur(12px) !important;
-webkit-backdrop-filter: blur(12px) !important;
border: 1px solid rgba(255,255,255,.25) !important;
box-shadow: 0 4px 14px rgba(31,38,135,.15);
}
section[data-testid=stSidebar] button[data-testid="stBaseButton-secondary"]:hover,
section[data-testid=stSidebar] button[kind="secondary"]:hover {
background: rgba(255,255,255,.25) !important;
transform: translateX(8px) !important;
border-left: 4px solid rgba(255,255,255,.85) !important;
padding-left: 20px !important;
}
section[data-testid=stSidebar] button[data-testid="stBaseButton-primary"],
section[data-testid=stSidebar] button[kind="primary"] {
background: linear-gradient(135deg, rgba(255,255,255,.35), rgba(255,255,255,.15)) !important;
font-size: 1.4rem !important; font-weight: 800 !important;
box-shadow: 0 10px 30px rgba(31,38,135,.35), inset 0 1px 0 rgba(255,255,255,.5) !important;
border: 2px solid rgba(255,255,255,.6) !important;
transform: scale(1.02) !important;
}
/* ---------- METRICS / CARDS: Glass + Large ---------- */
div[data-testid=stMetric] {
background: rgba(255,255,255,.18);
backdrop-filter: blur(20px) saturate(180%);
-webkit-backdrop-filter: blur(20px) saturate(180%);
border: 2px solid rgba(255,255,255,.35);
border-radius: 20px; padding: 24px;
color: #ffffff;
box-shadow: 0 10px 40px rgba(31,38,135,.25);
text-align: center;
}
div[data-testid=stMetric] label {
color: #ffffff !important;
font-size: 1.2rem !important;
font-weight: 600 !important;
}
div[data-testid=stMetric] [data-testid=stMetricValue] {
color: #ffffff !important;
font-size: 2.4rem !important;
font-weight: 900 !important;
}
/* ---------- CHARTS: Glass frames + transparent canvas ---------- */
div[data-testid="stArrowVegaLiteChart"],
div[data-testid="stVegaLiteChart"] {
background: rgba(255,255,255,.12) !important;
backdrop-filter: blur(20px) saturate(180%) !important;
-webkit-backdrop-filter: blur(20px) saturate(180%) !important;
border: 2px solid rgba(255,255,255,.3) !important;
border-radius: 20px !important;
padding: 20px !important;
box-shadow: 0 10px 40px rgba(31,38,135,.3) !important;
margin-bottom: 16px !important;
width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
overflow: hidden !important;
}
div[data-testid="stArrowVegaLiteChart"] > div,
div[data-testid="stVegaLiteChart"] > div,
div[data-testid="stArrowVegaLiteChart"] > div > div,
div[data-testid="stVegaLiteChart"] > div > div {
width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div[data-testid="stArrowVegaLiteChart"] canvas,
div[data-testid="stVegaLiteChart"] canvas {
border-radius: 16px;
background: transparent !important;
max-width: 100% !important;
box-sizing: border-box !important;
}
/* ---------- FILE UPLOADER ---------- */
div[data-testid=stFileUploader] section {
background: rgba(255,255,255,.15) !important;
backdrop-filter: blur(14px) !important;
-webkit-backdrop-filter: blur(14px) !important;
border: 2px dashed rgba(255,255,255,.5) !important;
border-radius: 16px !important; color: #ffffff !important;
padding: 24px !important;
}
div[data-testid=stFileUploader] section:hover {
background: rgba(255,255,255,.25) !important;
border-color: rgba(255,255,255,.8) !important;
}
/* ---------- DATAFRAMES: Glass ---------- */
div[data-testid="stDataFrame"] {
background: rgba(255,255,255,.1) !important;
backdrop-filter: blur(16px) !important;
-webkit-backdrop-filter: blur(16px) !important;
border: 2px solid rgba(255,255,255,.25) !important;
border-radius: 16px !important;
padding: 12px !important;
overflow: hidden !important;
}
div[data-testid="stDataFrame"] table {
font-size: 1.1rem !important;
}
/* ---------- DATAFRAMES & CHARTS: Blue → Lavender → Purple Glass ---------- */
div[data-testid="stDataFrame"] {
background: linear-gradient(135deg, rgba(110,168,255,.18), rgba(143,124,255,.16), rgba(185,140,255,.18)) !important;
backdrop-filter: blur(20px) saturate(180%) !important;
-webkit-backdrop-filter: blur(20px) saturate(180%) !important;
border: 2px solid rgba(255,255,255,.25) !important;
border-radius: 20px !important;
overflow: hidden !important;
box-shadow: 0 10px 40px rgba(60,40,120,.28) !important;
}
div[data-testid="stArrowVegaLiteChart"],
div[data-testid="stVegaLiteChart"] {
background: linear-gradient(135deg, rgba(110,168,255,.18), rgba(143,124,255,.16), rgba(185,140,255,.18)) !important;
backdrop-filter: blur(20px) saturate(180%) !important;
-webkit-backdrop-filter: blur(20px) saturate(180%) !important;
border: 2px solid rgba(255,255,255,.25) !important;
border-radius: 20px !important;
padding: 12px !important;
box-shadow: 0 10px 40px rgba(60,40,120,.28) !important;
}
/* ---------- DATAFRAME: FULL-WIDTH GLASS TABLE ---------- */
.ui-dataframe-shell {
width: 100%;
max-width: 100%;
margin: 8px 0 20px 0;
padding: 0;
border: 2px solid rgba(255,255,255,.28);
border-radius: 20px;
overflow: hidden;
background: linear-gradient(
135deg,
rgba(110,168,255,.18),
rgba(143,124,255,.16),
rgba(185,140,255,.20)
);
backdrop-filter: blur(20px) saturate(180%);
-webkit-backdrop-filter: blur(20px) saturate(180%);
box-shadow: 0 10px 40px rgba(40,25,100,.28);
}
.ui-dataframe-scroll {
width: 100%;
max-height: var(--df-height);
overflow: auto;
scrollbar-width: thin;
scrollbar-color: rgba(255,255,255,.45) rgba(255,255,255,.08);
}
.ui-dataframe-scroll::-webkit-scrollbar {
width: 9px;
height: 9px;
}
.ui-dataframe-scroll::-webkit-scrollbar-track {
background: rgba(255,255,255,.06);
}
.ui-dataframe-scroll::-webkit-scrollbar-thumb {
background: rgba(255,255,255,.35);
border-radius: 20px;
}
table.ui-dataframe {
width: 100% !important;
min-width: 760px;
border-collapse: separate;
border-spacing: 0;
color: #FFFFFF !important;
font-family: Inter, Segoe UI, Arial, sans-serif;
font-size: 15px;
background: rgba(255,255,255,.035);
}
table.ui-dataframe thead th {
position: sticky;
top: 0;
z-index: 3;
padding: 13px 16px;
text-align: left;
white-space: nowrap;
color: #FFFFFF !important;
font-weight: 800;
letter-spacing: .2px;
background: linear-gradient(
90deg,
rgba(101,139,255,.68),
rgba(143,124,255,.66),
rgba(188,126,255,.66)
) !important;
border-right: 1px solid rgba(255,255,255,.20);
border-bottom: 1px solid rgba(255,255,255,.32);
}
table.ui-dataframe tbody td {
padding: 11px 16px;
white-space: nowrap;
color: #FFFFFF !important;
background: rgba(255,255,255,.055) !important;
border-right: 1px solid rgba(255,255,255,.12);
border-bottom: 1px solid rgba(255,255,255,.10);
vertical-align: middle;
}
table.ui-dataframe tbody tr:nth-child(even) td {
background: rgba(255,255,255,.085) !important;
}
table.ui-dataframe tbody tr:hover td {
background: rgba(255,255,255,.17) !important;
}
table.ui-dataframe thead th:last-child,
table.ui-dataframe tbody td:last-child {
border-right: none;
}
.ui-empty-table {
width: 100%;
min-height: 100px;
display: flex;
align-items: center;
justify-content: center;
margin: 8px 0 20px 0;
border: 2px solid rgba(255,255,255,.22);
border-radius: 18px;
background: rgba(255,255,255,.08);
color: #FFFFFF;
font-weight: 700;
backdrop-filter: blur(16px);
}
/* ---------- PLOTLY: REMOVE THE BLACK INNER CANVAS ---------- */
div[data-testid="stPlotlyChart"] {
width: 100% !important;
min-width: 0 !important;
margin: 0 0 18px 0 !important;
padding: 0 !important;
background: transparent !important;
border-radius: 20px !important;
overflow: hidden !important;
box-shadow: none !important;
}
div[data-testid="stPlotlyChart"] > div {
width: 100% !important;
background: transparent !important;
border-radius: 20px !important;
}
div[data-testid="stPlotlyChart"] .plotly,
div[data-testid="stPlotlyChart"] .js-plotly-plot,
div[data-testid="stPlotlyChart"] .plot-container {
width: 100% !important;
background: transparent !important;
}
div[data-testid="stPlotlyChart"] svg {
border-radius: 20px !important;
}
/* ---------- TABS: Large and clear ---------- */
div[data-testid="stTabs"] {
margin-bottom: 24px !important;
}
div[data-testid="stTabs"] button[data-testid="stTab"] {
background: rgba(255,255,255,.1) !important;
backdrop-filter: blur(12px) !important;
color: #ffffff !important;
font-size: 1.25rem !important;
font-weight: 700 !important;
border: 2px solid rgba(255,255,255,.25) !important;
border-radius: 14px !important;
margin-right: 8px !important;
padding: 12px 24px !important;
transition: all 0.3s ease !important;
}
div[data-testid="stTabs"] button[data-testid="stTab"][aria-selected="true"] {
background: rgba(255,255,255,.3) !important;
color: #ffffff !important;
font-weight: 800 !important;
border-color: rgba(255,255,255,.7) !important;
box-shadow: 0 4px 16px rgba(31,38,135,.3);
}
/* ---------- PROGRESS BAR ---------- */
div[data-testid="stProgress"] > div {
background: rgba(255,255,255,.15) !important;
border-radius: 12px !important;
height: 24px !important;
}
div[data-testid="stProgress"] > div > div > div {
background: linear-gradient(90deg, #8ab4ff, #c8a2ff) !important;
border-radius: 12px !important;
}
/* ---------- EXPANDERS ---------- */
div[data-testid="stExpander"] details {
background: rgba(255,255,255,.1) !important;
backdrop-filter: blur(16px) !important;
-webkit-backdrop-filter: blur(16px) !important;
border: 2px solid rgba(255,255,255,.25) !important;
border-radius: 18px !important;
padding: 16px 20px !important;
margin-bottom: 16px !important;
}
div[data-testid="stExpander"] summary {
color: #ffffff !important;
font-size: 1.3rem !important;
font-weight: 700 !important;
}
/* ---------- CHAT BUBBLES: Glass + Large ---------- */
.msg-row { display: flex; margin: 16px 0; }
.msg-row.right { justify-content: flex-end; }
.bubble-user {
background: linear-gradient(135deg, rgba(255,255,255,.3), rgba(255,255,255,.1));
backdrop-filter: blur(20px) saturate(200%);
-webkit-backdrop-filter: blur(20px) saturate(200%);
color: #ffffff; max-width: 80%; padding: 18px 24px;
border-radius: 24px 24px 8px 24px;
border: 2px solid rgba(255,255,255,.4);
box-shadow: 0 10px 40px rgba(31,38,135,.3);
font-size: 1.15rem !important;
line-height: 1.6 !important;
}
.bubble-ai {
background: rgba(255,255,255,.15);
backdrop-filter: blur(20px) saturate(180%);
-webkit-backdrop-filter: blur(20px) saturate(180%);
color: #ffffff; max-width: 80%; padding: 18px 24px;
border-radius: 24px 24px 24px 8px;
border: 2px solid rgba(255,255,255,.25);
box-shadow: 0 8px 32px rgba(31,38,135,.2);
font-size: 1.15rem !important;
line-height: 1.6 !important;
}
.bcode {
background: rgba(20,10,50,.5);
backdrop-filter: blur(12px);
-webkit-backdrop-filter: blur(12px);
color: #f0f0ff; padding: 16px; border-radius: 16px;
font-family: 'Fira Code', monospace; font-size: 1.05rem; margin: 12px 0; white-space: pre-wrap;
border: 1px solid rgba(255,255,255,.2);
line-height: 1.5 !important;
}
.profile-head {
background: linear-gradient(135deg, rgba(255,255,255,.25), rgba(255,255,255,.08));
backdrop-filter: blur(20px) saturate(180%);
-webkit-backdrop-filter: blur(20px) saturate(180%);
border-radius: 24px; padding: 24px 28px; color: #ffffff;
display: flex; gap: 20px; align-items: center; margin-bottom: 24px;
border: 2px solid rgba(255,255,255,.35);
box-shadow: 0 12px 40px rgba(31,38,135,.3);
}
.purple { color: #ffe9f5; font-weight: 700; }
.center { text-align: center; }
.admin-badge {
background: linear-gradient(135deg, rgba(255,255,255,.35), rgba(255,255,255,.15));
color: #ffffff; padding: 6px 14px; border-radius: 8px;
font-size: 1rem; font-weight: 800;
border: 1px solid rgba(255,255,255,.5);
backdrop-filter: blur(10px);
-webkit-backdrop-filter: blur(10px);
}
/* ---------- ALERTS ---------- */
div[data-testid="stAlert"] {
background: rgba(255,255,255,.15) !important;
backdrop-filter: blur(16px) !important;
-webkit-backdrop-filter: blur(16px) !important;
border: 2px solid rgba(255,255,255,.35) !important;
border-radius: 16px !important;
color: #ffffff !important;
padding: 20px !important;
font-size: 1.15rem !important;
}
div[data-testid="stAlert"] * { color: #ffffff !important; }
/* ---------- SPLASH centered ---------- */
div[data-testid="stVerticalBlock"]:has(.splash-btn-marker) {
min-height: calc(100vh - 150px);
display: flex !important; flex-direction: column !important;
justify-content: center !important;
}
div[data-testid="stElementContainer"]:has(.splash-btn-marker) { display: none !important; }
div[data-testid="stElementContainer"]:has(.splash-btn-marker) + div { margin-top: -10px !important; }
div[data-testid="stElementContainer"]:has(.splash-btn-marker) + div,
div[data-testid="stElementContainer"]:has(.splash-btn-marker) + div > div,
div[data-testid="stElementContainer"]:has(.splash-btn-marker) + div .stButton {
width: 100% !important; display: block !important;
}
div[data-testid="stElementContainer"]:has(.splash-btn-marker) + div .stButton>button {
width: 600px !important; max-width: 96% !important; margin: 0 auto !important;
display: block !important; min-height: 88px !important; font-size: 2rem !important;
font-weight: 900 !important; border-radius: 24px !important;
animation: splashGlow 2.5s ease-in-out infinite !important;
}
div[data-testid="stElementContainer"]:has(.splash-btn-marker) + div .stButton>button:hover {
transform: scale(1.05) !important;
}
@keyframes splashGlow {
0%,100% { box-shadow: 0 0 24px rgba(255,255,255,.4), inset 0 1px 0 rgba(255,255,255,.5); }
50%     { box-shadow: 0 0 50px rgba(255,255,255,.8), inset 0 1px 0 rgba(255,255,255,.6); }
}
/* ---------- CODE BLOCKS ---------- */
code, pre, div[data-testid="stCodeBlock"] {
color: #f0f0ff !important;
background: rgba(20,10,50,.5) !important;
backdrop-filter: blur(12px);
-webkit-backdrop-filter: blur(12px);
border: 2px solid rgba(255,255,255,.15) !important;
border-radius: 16px !important;
font-size: 1.1rem !important;
padding: 16px !important;
}
/* ---------- HEADER ---------- */
header[data-testid="stHeader"] {
background: transparent !important;
backdrop-filter: blur(12px);
-webkit-backdrop-filter: blur(12px);
}
/* ---------- FORMS (login/signup) glass card ---------- */
div[data-testid="stForm"] {
background: rgba(255,255,255,.12);
backdrop-filter: blur(20px) saturate(180%);
-webkit-backdrop-filter: blur(20px) saturate(180%);
border: 2px solid rgba(255,255,255,.3);
border-radius: 24px;
padding: 32px;
box-shadow: 0 16px 48px rgba(31,38,135,.3);
margin-bottom: 24px;
}
/* ---------- SLIDER / RADIO dots ---------- */
div[data-testid="stSlider"] { color: #ffffff !important; }
/* ---------- MOBILE RESPONSIVE ---------- */
@media (max-width: 768px) {
html, body { font-size: 18px !important; }
.stMarkdown h1 { font-size: 2rem !important; }
.stMarkdown h2 { font-size: 1.6rem !important; }
.stMarkdown h3 { font-size: 1.3rem !important; }
div[data-testid=stMetric] [data-testid=stMetricValue] { font-size: 1.8rem !important; }
section[data-testid=stSidebar] .stButton > button {
font-size: 1.15rem !important;
padding: 14px 18px !important;
min-height: 56px !important;
}
.stButton>button { font-size: 1.2rem !important; min-height: 56px !important; }
.bubble-user, .bubble-ai { font-size: 1rem !important; padding: 14px 18px !important; }
}
/* ---------- AI MENTOR CHAT BOX ---------- */
div[data-testid="stBottom"],
div[data-testid="stBottomBlockContainer"] {
background: transparent !important;
background-color: transparent !important;
box-shadow: none !important;
border: none !important;
}
div[data-testid="stBottom"]::before,
div[data-testid="stBottom"]::after,
div[data-testid="stBottomBlockContainer"]::before,
div[data-testid="stBottomBlockContainer"]::after {
background: transparent !important;
box-shadow: none !important;
border: none !important;
}
div[data-testid="stChatInput"] {
background: transparent !important;
border: none !important;
box-shadow: none !important;
padding: 6px 0 14px !important;
}
div[data-testid="stChatInput"] > div {
background: rgba(255, 255, 255, 0.10) !important;
border: 1px solid rgba(255, 255, 255, 0.35) !important;
border-radius: 15px !important;
box-shadow: 0 8px 28px rgba(31, 38, 135, 0.20) !important;
backdrop-filter: blur(14px) !important;
-webkit-backdrop-filter: blur(14px) !important;
}
div[data-testid="stChatInput"] [data-baseweb="textarea"],
div[data-testid="stChatInput"] [data-baseweb="base-input"],
div[data-testid="stChatInput"] textarea {
background: transparent !important;
border: none !important;
box-shadow: none !important;
color: #ffffff !important;
}
div[data-testid="stChatInput"] textarea::placeholder {
color: rgba(255, 255, 255, 0.72) !important;
opacity: 1 !important;
}
div[data-testid="stChatInput"] textarea:focus {
outline: none !important;
background: transparent !important;
border: none !important;
box-shadow: none !important;
}
div[data-testid="stChatInput"] button {
background: rgba(255, 255, 255, 0.18) !important;
color: #ffffff !important;
border: 1px solid rgba(255, 255, 255, 0.22) !important;
border-radius: 10px !important;
}
div[data-testid="stChatInput"] button:hover {
background: rgba(255, 255, 255, 0.28) !important;
}
footer {
background: transparent !important;
}
/* ================================================================
FINAL POLISHED GLASS CONTROLS
================================================================ */
/* ---------- ALL BUTTONS ---------- */
.stButton > button,
.stFormSubmitButton > button,
button[data-testid="stBaseButton-secondary"],
button[data-testid="stBaseButton-primary"],
button[kind="secondary"],
button[kind="primary"] {
width: auto !important;
min-height: 58px !important;
padding: 12px 22px !important;
border-radius: 14px !important;
border: 1px solid rgba(255,255,255,.38) !important;
color: #ffffff !important;
background: rgba(255,255,255,.14) !important;
background-image: none !important;
backdrop-filter: blur(16px) saturate(160%) !important;
-webkit-backdrop-filter: blur(16px) saturate(160%) !important;
box-shadow:
0 6px 18px rgba(31,38,135,.18),
inset 0 1px 0 rgba(255,255,255,.20) !important;
font-size: 1.18rem !important;
font-weight: 700 !important;
letter-spacing: .1px !important;
transition: transform .2s ease, background .2s ease,
border-color .2s ease, box-shadow .2s ease !important;
}
.stButton > button:hover,
.stFormSubmitButton > button:hover,
button[data-testid="stBaseButton-secondary"]:hover,
button[kind="secondary"]:hover {
background: rgba(255,255,255,.24) !important;
border-color: rgba(255,255,255,.70) !important;
transform: translateY(-2px) !important;
box-shadow:
0 10px 24px rgba(31,38,135,.28),
inset 0 1px 0 rgba(255,255,255,.28) !important;
}
.stButton > button:active,
.stFormSubmitButton > button:active {
transform: translateY(0) scale(.98) !important;
}
button[data-testid="stBaseButton-primary"],
button[kind="primary"],
.stFormSubmitButton > button {
background: linear-gradient(
135deg,
rgba(117,151,255,.62),
rgba(183,93,255,.58)
) !important;
border-color: rgba(255,255,255,.58) !important;
box-shadow:
0 8px 24px rgba(75,55,170,.28),
inset 0 1px 0 rgba(255,255,255,.35) !important;
}
button[data-testid="stBaseButton-primary"]:hover,
button[kind="primary"]:hover,
.stFormSubmitButton > button:hover {
background: linear-gradient(
135deg,
rgba(135,170,255,.76),
rgba(199,108,255,.72)
) !important;
border-color: rgba(255,255,255,.82) !important;
}
/* ---------- LANGUAGE SELECTION BUTTONS ---------- */
div[data-testid="stButton"] > button {
position: relative !important;
overflow: hidden !important;
isolation: isolate !important;
}
div[data-testid="stButton"] > button::before {
content: "✦" !important;
position: absolute !important;
right: 14px !important;
top: 9px !important;
font-size: 12px !important;
opacity: .55 !important;
transform: scale(.85) rotate(0deg) !important;
animation: mentorSpark 2.2s ease-in-out infinite !important;
pointer-events: none !important;
z-index: 2 !important;
}
div[data-testid="stButton"] > button::after {
content: "" !important;
position: absolute !important;
left: -35% !important;
top: 0 !important;
width: 28% !important;
height: 100% !important;
background: linear-gradient(90deg, transparent, rgba(255,255,255,.24), transparent) !important;
transform: skewX(-20deg) !important;
animation: mentorShine 3.8s ease-in-out infinite !important;
pointer-events: none !important;
z-index: 1 !important;
}
div[data-testid="stButton"] > button:hover::before {
opacity: 1 !important;
animation-duration: .85s !important;
}
@keyframes mentorSpark {
0%, 100% { transform: scale(.75) rotate(0deg); opacity: .35; }
50% { transform: scale(1.18) rotate(18deg); opacity: 1; }
}
@keyframes mentorShine {
0%, 55% { left: -35%; }
75%, 100% { left: 125%; }
}
div[data-testid="stButton"] > button {
min-height: 66px !important;
border-radius: 16px !important;
padding: 10px 34px 10px 18px !important;
background: linear-gradient(135deg, rgba(120,150,255,.36), rgba(205,105,255,.30)) !important;
border: 1px solid rgba(255,255,255,.42) !important;
box-shadow: 0 7px 20px rgba(31,38,135,.20), inset 0 1px 0 rgba(255,255,255,.24) !important;
transition: transform .22s ease, box-shadow .22s ease, border-color .22s ease, background .22s ease !important;
}
div[data-testid="stButton"] > button:hover {
transform: translateY(-4px) scale(1.015) !important;
background: linear-gradient(135deg, rgba(130,165,255,.55), rgba(215,115,255,.48)) !important;
border-color: rgba(255,255,255,.78) !important;
box-shadow: 0 13px 28px rgba(31,38,135,.30), inset 0 1px 0 rgba(255,255,255,.34) !important;
}
div[data-testid="stButton"] > button:active {
transform: translateY(-1px) scale(.985) !important;
}
section[data-testid="stSidebar"] .stButton > button {
width: 100% !important;
min-height: 54px !important;
justify-content: center !important;
padding: 12px 18px !important;
border-radius: 14px !important;
font-size: 1.05rem !important;
}
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"],
section[data-testid="stSidebar"] button[kind="primary"] {
transform: none !important;
background: rgba(255,255,255,.28) !important;
border-color: rgba(255,255,255,.70) !important;
}
/* ---------- TEXT INPUTS / PASSWORD / TEXTAREA ---------- */
.stTextInput > div > div,
.stTextArea > div > div,
div[data-testid="stNumberInput"] > div,
div[data-baseweb="input"],
div[data-baseweb="textarea"] {
background: rgba(255,255,255,.13) !important;
border: 1px solid rgba(255,255,255,.34) !important;
border-radius: 13px !important;
box-shadow:
inset 0 1px 0 rgba(255,255,255,.10),
0 4px 14px rgba(31,38,135,.10) !important;
backdrop-filter: blur(14px) saturate(160%) !important;
-webkit-backdrop-filter: blur(14px) saturate(160%) !important;
}
.stTextInput input,
.stTextArea textarea,
div[data-testid="stNumberInput"] input {
background: transparent !important;
color: #ffffff !important;
border: none !important;
outline: none !important;
box-shadow: none !important;
border-radius: 12px !important;
}
.stTextInput > div > div:focus-within,
.stTextArea > div > div:focus-within,
div[data-testid="stNumberInput"] > div:focus-within,
div[data-baseweb="input"]:focus-within,
div[data-baseweb="textarea"]:focus-within {
border-color: rgba(255,255,255,.72) !important;
background: rgba(255,255,255,.19) !important;
box-shadow:
0 0 0 2px rgba(255,255,255,.10),
0 8px 24px rgba(31,38,135,.18) !important;
}
.stTextInput input::placeholder,
.stTextArea textarea::placeholder,
div[data-testid="stNumberInput"] input::placeholder {
color: rgba(255,255,255,.62) !important;
opacity: 1 !important;
}
/* ---------- SELECTBOX / MULTISELECT - ENHANCED GLASS ---------- */
div[data-testid="stSelectbox"] > div,
div[data-testid="stMultiSelect"] > div,
div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
div[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
div[data-testid="stSelectbox"] [data-baseweb="select"],
div[data-testid="stMultiSelect"] [data-baseweb="select"],
div[data-testid="stSelectbox"] > div > div,
div[data-testid="stMultiSelect"] > div > div {
background: rgba(255,255,255,.15) !important;
background-color: rgba(255,255,255,.15) !important;
color: #ffffff !important;
border: 1.5px solid rgba(255,255,255,.40) !important;
border-radius: 14px !important;
box-shadow: 0 4px 14px rgba(31,38,135,.12) !important;
backdrop-filter: blur(16px) saturate(170%) !important;
-webkit-backdrop-filter: blur(16px) saturate(170%) !important;
transition: all 0.3s ease !important;
}
div[data-testid="stSelectbox"] > div:hover,
div[data-testid="stMultiSelect"] > div:hover,
div[data-testid="stSelectbox"] [data-baseweb="select"] > div:hover,
div[data-testid="stMultiSelect"] [data-baseweb="select"] > div:hover {
background: rgba(255,255,255,.22) !important;
background-color: rgba(255,255,255,.22) !important;
border-color: rgba(255,255,255,.65) !important;
box-shadow: 0 6px 20px rgba(31,38,135,.18) !important;
}
div[data-testid="stSelectbox"] [data-baseweb="select"] *,
div[data-testid="stMultiSelect"] [data-baseweb="select"] *,
div[data-testid="stSelectbox"] *,
div[data-testid="stMultiSelect"] * {
color: #ffffff !important;
}
div[role="listbox"],
ul[role="listbox"] {
background: rgba(55,45,90,.96) !important;
color: #ffffff !important;
border: 1px solid rgba(255,255,255,.30) !important;
border-radius: 12px !important;
backdrop-filter: blur(18px) !important;
-webkit-backdrop-filter: blur(18px) !important;
box-shadow: 0 14px 40px rgba(20,10,50,.35) !important;
}
div[role="option"] {
color: #ffffff !important;
background: transparent !important;
}
div[role="option"]:hover,
div[role="option"][aria-selected="true"] {
background: rgba(255,255,255,.16) !important;
color: #ffffff !important;
}
/* ---------- FILE UPLOADER BUTTON ---------- */
div[data-testid="stFileUploader"] button {
min-height: 44px !important;
padding: 9px 18px !important;
border-radius: 12px !important;
background: rgba(255,255,255,.16) !important;
border: 1px solid rgba(255,255,255,.42) !important;
color: #ffffff !important;
box-shadow: 0 5px 16px rgba(31,38,135,.16) !important;
}
div[data-testid="stFileUploader"] button:hover {
background: rgba(255,255,255,.27) !important;
border-color: rgba(255,255,255,.72) !important;
}
/* ---------- CHECKBOX / RADIO ---------- */
div[data-testid="stCheckbox"] label,
div[data-testid="stRadio"] label {
color: #ffffff !important;
}
/* ---------- CHAT INPUT: keep only the glass field ---------- */
div[data-testid="stBottom"],
div[data-testid="stBottomBlockContainer"] {
background: transparent !important;
background-color: transparent !important;
box-shadow: none !important;
border: none !important;
}
div[data-testid="stBottom"] > div,
div[data-testid="stBottomBlockContainer"] > div {
background: transparent !important;
box-shadow: none !important;
}
div[data-testid="stChatInput"] {
background: transparent !important;
border: none !important;
box-shadow: none !important;
padding: 6px 0 12px !important;
}
div[data-testid="stChatInput"] > div {
background: rgba(255,255,255,.12) !important;
border: 1px solid rgba(255,255,255,.40) !important;
border-radius: 15px !important;
box-shadow:
0 8px 26px rgba(31,38,135,.18),
inset 0 1px 0 rgba(255,255,255,.12) !important;
backdrop-filter: blur(16px) saturate(160%) !important;
-webkit-backdrop-filter: blur(16px) saturate(160%) !important;
}
div[data-testid="stChatInput"] textarea {
background: transparent !important;
color: #ffffff !important;
border: none !important;
box-shadow: none !important;
}
div[data-testid="stChatInput"] textarea::placeholder {
color: rgba(255,255,255,.68) !important;
}
div[data-testid="stChatInput"] button {
background: rgba(255,255,255,.18) !important;
color: #ffffff !important;
border: 1px solid rgba(255,255,255,.28) !important;
border-radius: 10px !important;
}
div[data-testid="stChatInput"] button:hover {
background: rgba(255,255,255,.30) !important;
border-color: rgba(255,255,255,.58) !important;
}
/* ---------- CODE EDITOR TEXTAREA: TRANSPARENT GLASS ---------- */
div[data-testid="stTextArea"] {
background: transparent !important;
}
div[data-testid="stTextArea"] > div {
background: rgba(255,255,255,.12) !important;
backdrop-filter: blur(20px) saturate(180%) !important;
-webkit-backdrop-filter: blur(20px) saturate(180%) !important;
border: 2px solid rgba(255,255,255,.35) !important;
border-radius: 20px !important;
box-shadow: 0 10px 40px rgba(31,38,135,.25) !important;
overflow: hidden !important;
}
div[data-testid="stTextArea"] textarea {
background: transparent !important;
color: #ffffff !important;
border: none !important;
box-shadow: none !important;
font-family: 'Fira Code', 'Consolas', 'Monaco', monospace !important;
font-size: 1rem !important;
line-height: 1.6 !important;
padding: 20px !important;
}
div[data-testid="stTextArea"] textarea::placeholder {
color: rgba(255,255,255,.6) !important;
font-style: italic !important;
}
div[data-testid="stTextArea"] textarea:focus {
background: transparent !important;
border: none !important;
box-shadow: none !important;
outline: none !important;
}
/* ---------- MOBILE ---------- */
@media (max-width: 768px) {
.stButton > button,
.stFormSubmitButton > button {
min-height: 46px !important;
padding: 9px 16px !important;
font-size: .95rem !important;
}
section[data-testid="stSidebar"] .stButton > button {
min-height: 50px !important;
font-size: 1rem !important;
}
}
/* ============================================================
EXACT DASHBOARD THEME — dark navy / electric blue / purple
============================================================ */
:root{
--dash-bg:#070824;
--dash-panel:#10133b;
--dash-panel-2:#17194a;
--dash-blue:#2d75ff;
--dash-purple:#7b36e8;
--dash-pink:#a72d91;
--dash-text:#f7f7ff;
--dash-muted:#b9b9d5;
--dash-border:rgba(125,122,255,.34);
}
/* App canvas */
.stApp{
background:
radial-gradient(circle at 78% 12%, rgba(94,44,201,.30), transparent 34%),
radial-gradient(circle at 98% 60%, rgba(42,71,190,.20), transparent 28%),
linear-gradient(135deg,#05061b 0%,#090a2b 48%,#12082c 100%) !important;
background-attachment:fixed !important;
}
.stApp::before{
background:
radial-gradient(circle at 22% 18%,rgba(46,108,255,.12),transparent 24%),
radial-gradient(circle at 85% 82%,rgba(161,39,205,.13),transparent 30%) !important;
}
.main .block-container{
max-width:1320px !important;
padding:22px 34px 42px !important;
}
/* Keep normal Streamlit typography compact like the reference */
html,body,[class*="css"]{font-size:18px !important;}
.stMarkdown,.stMarkdown *{text-shadow:none !important;}
.stMarkdown p,.stMarkdown li{font-size:1.18rem !important;line-height:1.55 !important;margin-bottom:.65rem !important;}
.stMarkdown h1{font-size:2.35rem !important;}
.stMarkdown h2{font-size:1.95rem !important;}
.stMarkdown h3{font-size:1.6rem !important;}
.stMarkdown h4{font-size:1.25rem !important;}
/* Sidebar */
section[data-testid="stSidebar"]{
width:330px !important;
min-width:330px !important;
background:
linear-gradient(180deg,rgba(10,11,43,.98),rgba(9,8,34,.98)) !important;
border-right:1px solid rgba(122,114,255,.35) !important;
box-shadow:12px 0 45px rgba(0,0,0,.22) !important;
}
section[data-testid="stSidebar"] .block-container{
padding:24px 20px 18px !important;
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2{
text-align:left !important;
font-size:1.28rem !important;
margin:0 0 25px !important;
letter-spacing:-.3px;
}
section[data-testid="stSidebar"] .stButton{
margin-bottom:8px !important;
}
section[data-testid="stSidebar"] .stButton>button{
min-height:50px !important;
padding:10px 15px !important;
border-radius:10px !important;
border:1px solid rgba(91,91,175,.22) !important;
background:rgba(25,26,72,.72) !important;
box-shadow:none !important;
font-size:.96rem !important;
font-weight:650 !important;
justify-content:flex-start !important;
color:#f4f4ff !important;
}
section[data-testid="stSidebar"] .stButton>button:hover{
transform:translateX(2px) !important;
background:rgba(48,49,116,.82) !important;
border-color:rgba(98,116,255,.72) !important;
}
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"],
section[data-testid="stSidebar"] button[kind="primary"]{
min-height:53px !important;
background:linear-gradient(100deg,#1d62ff 0%,#6739dc 100%) !important;
border:1px solid rgba(92,205,255,.9) !important;
box-shadow:0 7px 22px rgba(57,55,210,.34) !important;
}
section[data-testid="stSidebar"] hr{
border-color:rgba(125,122,255,.20) !important;
}
/* Dashboard greeting */
.dashboard-greeting{
margin:2px 0 18px;
}
.dashboard-greeting .hello{
font-size:1.7rem;
line-height:1.1;
font-weight:800;
color:#f9f9ff;
}
.dashboard-greeting .hello .wave{margin-right:7px;}
.dashboard-greeting .sub{
margin-top:7px;
color:#aeadc9;
font-size:.96rem;
}
/* KPI cards */
.dash-kpi{
height:108px;
box-sizing:border-box;
border-radius:13px;
padding:18px 20px;
position:relative;
overflow:hidden;
border:1px solid rgba(112,124,255,.55);
box-shadow:0 13px 35px rgba(0,0,0,.22);
display:flex;
align-items:center;
gap:15px;
}
.dash-kpi:after{
content:"";
position:absolute;
inset:-40% auto auto 55%;
width:160px;height:160px;
border-radius:50%;
background:rgba(255,255,255,.05);
}
.kpi-blue{background:linear-gradient(135deg,#27135f,#181d62);}
.kpi-cyan{background:linear-gradient(135deg,#16205d,#12386b);}
.kpi-green{background:linear-gradient(135deg,#123f49,#163b54);}
.kpi-pink{background:linear-gradient(135deg,#571a5c,#681d6c);}
.kpi-icon{
width:56px;height:56px;min-width:56px;
border-radius:50%;
display:grid;place-items:center;
font-size:1.72rem;
background:rgba(255,255,255,.12);
border:1px solid rgba(255,255,255,.18);
box-shadow:inset 0 0 18px rgba(255,255,255,.06);
}
.kpi-label{font-size:.78rem;color:#deddf0;margin-bottom:5px;}
.kpi-value{font-size:1.95rem;line-height:1;font-weight:850;color:#fff;}
/* Section headings */
.dash-section{
margin:17px 0 10px;
color:#f4f3ff;
font-size:1.02rem;
font-weight:800;
}
.dash-section .section-icon{margin-right:7px;}
/* Quick action buttons */
.dashboard-actions .stButton{margin-bottom:0 !important;}
.dashboard-actions .stButton>button{
min-height:51px !important;
border-radius:10px !important;
font-size:.94rem !important;
font-weight:750 !important;
border:1px solid rgba(92,116,255,.72) !important;
background:linear-gradient(100deg,#244fe0,#3e35a9) !important;
box-shadow:0 6px 20px rgba(0,0,0,.20) !important;
}
.dashboard-actions .stButton>button:hover{
transform:translateY(-2px) !important;
filter:brightness(1.10);
}
.dashboard-actions .stButton:nth-child(1)>button{background:linear-gradient(100deg,#274ce0,#4037bd) !important;}
.dashboard-actions .stButton:nth-child(2)>button{background:linear-gradient(100deg,#2257c8,#2f55b6) !important;}
.dashboard-actions .stButton:nth-child(3)>button{background:linear-gradient(100deg,#5131a9,#6632bc) !important;}
.dashboard-actions .stButton:nth-child(4)>button{background:linear-gradient(100deg,#9235a5,#a33191) !important;}
/* Continue learning */
.continue-card{
min-height:70px;
box-sizing:border-box;
padding:12px 16px;
border-radius:13px;
border:1px solid rgba(105,99,207,.42);
background:linear-gradient(100deg,rgba(21,22,66,.92),rgba(35,24,78,.82));
display:flex;align-items:center;justify-content:space-between;
}
.continue-card .title{font-weight:760;color:#f6f6ff;font-size:.92rem;}
.continue-card .meta{font-size:.78rem;color:#a9a8c5;margin-top:3px;}
.continue-card .progress-track{
width:100%;height:8px;margin-top:9px;border-radius:8px;background:#2b2a51;overflow:hidden;
}
.continue-card .progress-fill{
height:100%;border-radius:8px;background:linear-gradient(90deg,#10d77a,#13bff0);
}
.continue-percent{font-size:.82rem;font-weight:800;color:#17db7c;margin-left:14px;white-space:nowrap;}
.continue-button .stButton>button{
min-height:48px !important;border-radius:10px !important;
background:linear-gradient(135deg,#7130e9,#9c31d7) !important;
border:1px solid rgba(186,129,255,.82) !important;
font-size:.94rem !important;
}
/* Analytics cards */
.analytics-title{
margin:18px 0 9px;
font-size:1rem;
font-weight:780;
color:#f2f1ff;
}
.analytics-card{
border:1px solid rgba(91,89,175,.40);
border-radius:13px;
padding:0;
background:linear-gradient(145deg,rgba(17,18,55,.90),rgba(18,15,54,.78));
box-shadow:0 12px 34px rgba(0,0,0,.18);
overflow:hidden;
}
div[data-testid="stPlotlyChart"]{
margin:0 !important;
padding:0 !important;
}
div[data-testid="stPlotlyChart"] .plotly,
div[data-testid="stPlotlyChart"] .js-plotly-plot,
div[data-testid="stPlotlyChart"] .plot-container{
background:transparent !important;
}
.dashboard-chart-caption{
padding:12px 15px 0;
font-size:.86rem;
font-weight:760;
color:#e9e8f8;
}
/* Hide Streamlit chrome that makes the reference less exact */
#MainMenu{visibility:hidden;}
header[data-testid="stHeader"]{background:transparent !important;}
footer{visibility:hidden;}
[data-testid="stToolbar"]{visibility:hidden;}
/* Responsive */
@media (max-width:1000px){
section[data-testid="stSidebar"]{width:260px !important;min-width:260px !important;}
.main .block-container{padding:18px !important;}
}
@media (max-width:700px){
section[data-testid="stSidebar"]{width:240px !important;min-width:240px !important;}
.dash-kpi{height:94px;padding:13px;}
.kpi-icon{width:46px;height:46px;min-width:46px;font-size:1.35rem;}
.kpi-value{font-size:1.55rem;}
}
/* ---------- EXTRA-LARGE LANGUAGE BUTTONS ---------- */
div[data-testid="stElementContainer"]:has(.language-page-marker) + div [data-testid="stButton"] > button,
div[data-testid="stElementContainer"]:has(.language-page-marker) + div .stButton > button {
min-height: 150px !important;
min-width: 338px !important;
padding: 24px 20px !important;
border-radius: 20px !important;
font-size: 37px !important;
font-weight: 800 !important;
line-height: 1.3 !important;
}
div[data-testid="stElementContainer"]:has(.language-page-marker) + div [data-testid="stButton"] > button:hover,
div[data-testid="stElementContainer"]:has(.language-page-marker) + div .stButton > button:hover {
transform: translateY(-6px) scale(1.03) !important;
}
/* ---------- LARGE FONT MOBILE OVERRIDE ---------- */
@media (max-width:768px) {
html,body,[class*="css"] { font-size:16px !important; }
.stMarkdown p,.stMarkdown li { font-size:1.08rem !important; }
.stButton > button { font-size:1.12rem !important; min-height:58px !important; }
div[data-testid="stElementContainer"]:has(.language-page-marker) + div [data-testid="stButton"] > button,
div[data-testid="stElementContainer"]:has(.language-page-marker) + div .stButton > button {
min-height:100px !important;
min-width: 338px !important;
font-size:1.3rem !important;
}
}

/* ---------- FINAL TYPOGRAPHY GUARD: KEEP VISIBLE TEXT LARGE ---------- */
.stApp .stMarkdown p,
.stApp .stMarkdown li,
.stApp .stMarkdown span {
font-size: 1.45rem !important;
line-height: 1.65 !important;
}
.stApp .stButton > button,
.stApp .stButton > button p,
.stApp .stButton > button span,
.stApp .stButton > button div[data-testid="stMarkdownContainer"],
.stApp .stButton > button div[data-testid="stMarkdownContainer"] p {
font-size: 1.7rem !important;
font-weight: 850 !important;
line-height: 1.25 !important;
}
.stApp .stButton > button {
min-height: 76px !important;
}

/* ---------- SIDEBAR: LARGE FONT, COMPACT / PERFECT FIT ---------- */
section[data-testid="stSidebar"] {
    min-width: 400px !important;
    max-width: 400px !important;
    width: 400px !important;
    padding: 0.55rem 0.55rem 0.35rem 0.55rem !important;
}

section[data-testid="stSidebar"] > div {
    width: 400px !important;
}

section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    padding: 0.45rem 0.45rem 0.35rem 0.45rem !important;
}

section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
    padding: 0.25rem 0.15rem 0.25rem 0.15rem !important;
}

/* Sidebar title / headings */
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {
    font-size: 1.18rem !important;
    line-height: 1.2 !important;
    margin: 0.25rem 0 0.6rem 0 !important;
}

/* Navigation buttons: fit the wider font without wasting vertical space */
section[data-testid="stSidebar"] .stButton {
    margin: 0.18rem 0 !important;
}

section[data-testid="stSidebar"] .stButton > button {
    width: 100% !important;
    min-height: 68px !important;
    height: auto !important;
    padding: 14px 22px !important;
    margin: 0 !important;
    border-radius: 10px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    text-align: left !important;
    overflow: hidden !important;
}

section[data-testid="stSidebar"] .stButton > button p,
section[data-testid="stSidebar"] .stButton > button span,
section[data-testid="stSidebar"] .stButton > button div[data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] .stButton > button div[data-testid="stMarkdownContainer"] p {
    font-size: 1.25rem !important;
    line-height: 1.25 !important;
    font-weight: 750 !important;
    margin: 0 !important;
    padding: 0 !important;
    white-space: normal !important;
    overflow-wrap: anywhere !important;
}

/* Keep the small expand/collapse symbol from stealing width */
section[data-testid="stSidebar"] .stButton > button svg {
    width: 0.9rem !important;
    height: 0.9rem !important;
    flex-shrink: 0 !important;
}

section[data-testid="stSidebar"] .stButton > button [data-testid="stIconMaterial"] {
    font-size: 1rem !important;
    flex-shrink: 0 !important;
}

/* Sidebar dividers and bottom user area */
section[data-testid="stSidebar"] hr {
    margin: 0.55rem 0 !important;
}

section[data-testid="stSidebar"] [data-testid="stSidebarContent"] > div:last-child {
    padding-bottom: 0.2rem !important;
}

/* Prevent the sidebar from forcing horizontal overflow */
section[data-testid="stSidebar"] * {
    box-sizing: border-box !important;
    max-width: 100% !important;
}

</style>""", unsafe_allow_html=True)

# ----------------------------- MODEL LAYER -----------------------------
@st.cache_resource(show_spinner="Loading model from Hugging Face…")
def _load_pipe(model_id: str):
    from transformers import pipeline
    return pipeline("text-generation", model=model_id, torch_dtype="auto", device_map="auto")

def _local_generate(model_id: str, sysmsg: str, prompt: str, mt: int) -> str:
    """
    Local mode uses Ollama's HTTP API (no Hugging Face download/GPU pipeline).
    The model must already be pulled in Ollama. Configure it in Settings.
    """
    base_url = (ss.get("ollama_url") or OLLAMA_URL).strip().rstrip("/")
    model_name = (ss.get("ollama_model") or OLLAMA_MODEL_DEFAULT).strip()
    if not model_name:
        raise RuntimeError("Ollama model name is empty. Set it in Settings → AI Model Settings.")

    # Short explanation requests use a smaller context/output budget so local
    # CPU models do not spend a long time generating unnecessarily large answers.
    quick_request = int(mt) <= 350
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": sysmsg},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        # Keep the model warm between requests; this avoids repeated cold starts.
        "keep_alive": "10m",
        "options": {
            "num_predict": min(320 if quick_request else 1200, max(64, int(mt))),
            "num_ctx": 2048 if quick_request else 4096,
            "temperature": 0.15,
        },
    }
    request = urllib.request.Request(
        base_url + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=25 if quick_request else 90) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise RuntimeError(
            f"Cannot connect to Ollama at {base_url}. Start Ollama and check `ollama list`. "
            f"Connection detail: {reason}"
        ) from exc
    except TimeoutError as exc:
        raise RuntimeError("Ollama timed out. Try a smaller model or reduce the task size.") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("Ollama returned an invalid JSON response.") from exc

    answer = (data.get("message") or {}).get("content", "")
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError(
            f"Ollama returned an empty answer for model '{model_name}'. "
            "Check that this model exists using `ollama list`."
        )
    return answer.strip()

def _api_generate(model_id: str, sysmsg: str, prompt: str, mt: int) -> str:
    from huggingface_hub import InferenceClient
    # A bounded timeout prevents the UI from appearing frozen indefinitely.
    client = InferenceClient(
        token=ss.hf_token or os.environ.get("HF_TOKEN"),
        timeout=90,
    )
    r = client.chat_completion(
        model=model_id,
        messages=[{"role":"system","content":sysmsg},{"role":"user","content":prompt}],
        max_tokens=min(1200, max(64, int(mt))), temperature=0.2,
    )
    return r.choices[0].message.content

def _api_vision(img_bytes: bytes, prompt: str) -> str:
    from huggingface_hub import InferenceClient
    b64 = base64.b64encode(img_bytes).decode()
    r = InferenceClient(token=ss.hf_token or os.environ.get("HF_TOKEN")).chat_completion(
        model=VISION_MODEL, max_tokens=700,
        messages=[{"role":"user","content":[
            {"type":"image_url","url":f"data:image/png;base64,{b64}"},
            {"type":"text","text":prompt}
        ]}])
    return r.choices[0].message.content

def _local_vision(img_bytes: bytes, prompt: str) -> str:
    from transformers import AutoProcessor, AutoModelForImageTextToText
    from PIL import Image
    processor = AutoProcessor.from_pretrained(VISION_MODEL)
    model = AutoModelForImageTextToText.from_pretrained(VISION_MODEL, torch_dtype="auto", device_map="auto")
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    messages = [{"role":"user","content":[{"type":"image"},{"type":"text","text":prompt}]}]
    text = processor.apply_chat_template(messages, add_generation_prompt=True)
    inputs = processor(images=img, text=text, return_tensors="pt").to(model.device)
    out = model.generate(**inputs, max_new_tokens=700)
    return processor.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()

# ----------------------------- SMART CODE ANALYZER -----------------------------
def _guess_lang(code: str) -> str:
    if "#include <iostream" in code or "std::cout" in code: return "C++"
    if "#include <stdio" in code or "printf(" in code: return "C"
    if "System.out" in code or "public class" in code: return "Java"
    if "console.log" in code or "function " in code or "const " in code: return "JavaScript"
    return "Python"

def _line_explain(line: str, lang: str) -> Optional[str]:
    t = line.strip()
    if not t:
        return None
    if t.startswith("#") or t.startswith("//"):
        return "comment — a note for humans; the computer skips it."
    if lang == "Python":
        m = re.match(r"def\s+(\w+)\s*\(([^)]*)\)", t)
        if m: return f"defines a function **{m.group(1)}** with parameters `({m.group(2)})`."
        if t.startswith("return "): return f"sends the value `{t[7:]}` back to the caller."
        m = re.match(r"print\((.+)\)$", t)
        if m: return f"displays {m.group(1)} on the screen."
        m = re.match(r"for\s+(\w+)\s+in\s+range\(([^)]*)\):", t)
        if m: return f"loop — repeats the block with `{m.group(1)}` taking values range({m.group(2)})."
        if t.startswith("for ") and t.endswith(":"): return "loop — runs the indented block once per item."
        if t.startswith("while ") and t.endswith(":"): return f"loop — repeats while `{t[6:-1]}` is True."
        if t.startswith("if "): return f"decision — runs the block below only if `{t[3:-1]}` is True."
        if t.startswith("elif "): return f"otherwise, checks `{t[5:-1]}`."
        if t == "else:": return "otherwise — runs when the condition(s) above failed."
        m = re.match(r"(\w+)\s*=\s*int\(input\(([^)]*)\)\)", t)
        if m: return f"asks {m.group(2)} and stores the typed number in `{m.group(1)}`."
        m = re.match(r"(\w+)\s*=\s*input\(([^)]*)\)", t)
        if m: return f"asks {m.group(2)} and stores the typed text in `{m.group(1)}`."
        if t.startswith("import "): return f"imports the module `{t[7:]}`."
        if t.startswith("class "): return f"defines a class `{t[6:].rstrip(':').strip()}` — a blueprint for objects."
        m = re.match(r"(\w+)\s*=\s*(.+)$", t)
        if m and "==" not in t: return f"stores `{m.group(2)}` in the variable `{m.group(1)}`."
        return f"executes `{t}`."
    if lang == "C":
        if t.startswith("#include"): return "includes a header so its functions (like printf) can be used."
        if re.match(r"int\s+main\s*\(", t): return "the `main` function — the program starts here."
        m = re.match(r"printf\((.+)\);", t)
        if m: return f"prints {m.group(1)} to the console."
        if t.startswith("scanf"): return "reads a value typed by the user and stores it."
        if t.startswith("return 0"): return "ends main() — tells the OS the program finished OK."
        m = re.match(r"(int|float|char|double|long)\s+(\w+)\s*(=[^;]+)?;", t)
        if m: return f"declares a `{m.group(1)}` variable `{m.group(2)}`" + (f" = {m.group(3)[1:]}" if m.group(3) else "") + "."
        m = re.match(r"for\s*\((.*);(.*);(.*)\)", t)
        if m: return f"loop — start `{m.group(1).strip()}`, while `{m.group(2).strip()}`, update `{m.group(3).strip()}`."
        if t.startswith("if"): return "decision — runs the block only if the condition is true."
        m = re.match(r"(\w+)\s*\(([^)]*)\)\s*\{", t)
        if m: return f"defines function **{m.group(1)}**(`{m.group(2)}`)."
        return f"executes `{t}`."
    if lang == "C++":
        if t.startswith("#include"): return "includes a header — <iostream> provides std::cout / std::cin."
        if re.match(r"int\s+main\s*\(", t): return "the `main` function — program entry point."
        if "cout" in t: return "prints text/values to the console with `std::cout << …`."
        if "cin" in t: return "reads user input with `std::cin >> …`."
        if t.startswith("return 0"): return "ends the program successfully."
        if t.startswith("class ") or t.startswith("struct "): return "defines a class — a blueprint for objects."
        if "public" in t or "private" in t: return "access specifier — controls who can use the members below."
        m = re.match(r"(int|float|double|char|bool|std::string|auto)\s+(\w+)", t)
        if m: return f"declares variable `{m.group(2)}` of type `{m.group(1)}`."
        return f"executes `{t}`."
    if lang == "Java":
        if t.startswith("import "): return f"imports {t[7:].rstrip(';')} so its classes can be used."
        if t.startswith("public class") or t.startswith("class "): return "declares a class — every Java program lives in a class."
        if "static void main" in t: return "the `main` method — the JVM starts the program here."
        if "System.out.println" in t: return f"prints {t[t.index('(')+1:t.rindex(')')]} and a new line."
        if "Scanner" in t and "=" in t: return "creates a Scanner to read keyboard input."
        if t.startswith("return "): return "sends a value back to the caller."
        m = re.match(r"(int|double|String|boolean|char)\s+(\w+)\s*(=[^;]+)?;", t)
        if m: return f"declares `{m.group(1)} {m.group(2)}`" + (f" = {m.group(3)[1:]}" if m.group(3) else "") + "."
        return f"executes `{t}`."
    if lang == "JavaScript":
        m = re.match(r"(const|let|var)\s+(\w+)\s*=\s*(.+)$", t)
        if m: return f"declares a `{m.group(1)}` variable `{m.group(2)}` holding `{m.group(3).rstrip(';')}`."
        m = re.match(r"function\s+(\w+)\s*\(([^)]*)\)", t)
        if m: return f"defines function **{m.group(1)}**(`{m.group(2)}`)."
        m = re.match(r"console\.log\((.+)\);?$", t)
        if m: return f"prints {m.group(1)} to the console."
        if t.startswith("if"): return "decision — runs the block only if the condition is true."
        if t.startswith("for ") or t.startswith("while "): return "loop — repeats the block."
        if t.startswith("return "): return "returns a value from the function."
        return f"executes `{t}`."
    return f"executes `{t}`."

def _analyze(code: str, lang: str) -> List[Tuple[int, str, str]]:
    out = []
    for i, ln in enumerate(code.splitlines(), 1):
        e = _line_explain(ln, lang)
        if e:
            out.append((i, ln.strip(), e))
    return out

def demo_explain(code: str, lang: str) -> str:
    items = _analyze(code, lang)
    body = "\n".join(f"- `{ln}` → {e}" for _, ln, e in items)
    return (f"### 🧠 How this {lang} code works\n{body}\n"
    f"💡 **Tip:** press **▶ Run** to see the output, then change a value and run again!")

def demo_line(code: str, lang: str) -> str:
    items = _analyze(code, lang)
    return "### 🔍 Line-by-line\n" + "\n".join(f"**Line {i}:** `{ln}`\n➜ {e}" for i, ln, e in items)

def demo_summary(code: str, lang: str) -> str:
    p = []
    if any(k in code for k in ("def ", "int main", "static void main", "function ")):
        p.append("defines functions / an entry point")
    if any(k in code for k in ("input(", "scanf", "cin >>", "Scanner", "prompt(")):
        p.append("reads input from the user")
    if any(k in code for k in ("if ", "else", "switch")):
        p.append("makes decisions with conditions")
    if any(k in code for k in ("for ", "while")):
        p.append("repeats work using loops")
    if any(k in code for k in ("print", "printf", "cout", "println", "console.log")):
        p.append("shows the result on screen")
    return (f" This {lang} program " + ", ".join(p) + ".") if p else f" This {lang} program runs top to bottom."

CHAT_KB = [
    (("hello","hi ","hey"), "👋 Hello! I'm your AI Coding Mentor. Ask me to **explain code**, **write a program**, **debug an error**, or upload a 📷 screenshot of your error!"),
    (("what is a variable",), "A **variable** is a named container that stores a value in memory, e.g. `age = 15`. You can read and change it later. 📦"),
    (("what is a loop","for loop","while loop"), "A **loop** repeats code. `for i in range(3)` runs 3 times; `while cond:` runs as long as `cond` is True. 🔁"),
    (("what is a function",), "A **function** is a reusable named block of code: define it once (`def greet():`), call it many times (`greet()`). 🧩"),
    (("recursion",), "**Recursion** = a function calling itself. It always needs a *base case* (stop condition), e.g. `if n == 0: return 1`. 🌀"),
    (("what is oop","what is a class","what is a object",), "**OOP**: a `class` is a blueprint; an *object* is an instance built from it, with data (fields) and behaviour (methods). 🏗️"),
    (("debug","error","not working","bug"), "Let's debug! 🐞 Checklist:\n1. Read the error message line number.\n2. Check typos / variable names.\n3. `input()` returns str — convert with `int()`.\n4. Recursion needs a base case.\nPaste your code or upload a 📷 screenshot and I'll explain it!"),
    (("what is python",), "🐍 **Python** is a beginner-friendly, high-level language used in web, AI, data science and automation."),
    (("what is c++",), "🔷 **C++** is a fast, object-oriented language used in games, systems and competitive programming."),
    (("what is java",), "☕ **Java** runs on the JVM ('write once, run anywhere') — popular for Android and enterprise apps."),
    (("what is javascript",), "🟨 **JavaScript** makes web pages interactive and also powers servers via Node.js."),
    (("what is c ",), "⚙️ **C** is a small, fast systems language — the foundation of C++, Java and Python itself."),
]

def _extract_code_from_prompt(prompt: str) -> str:
    """Extract code from a prompt without inventing example code."""
    match = re.search(r"```(?:python|py)?\s*(.*?)```", prompt, re.I | re.S)
    if match:
        return match.group(1).strip()

    labels = ["CODE:", "SOURCE CODE:", "USER CODE:", "EXTRACTED CODE:"]
    upper = prompt.upper()
    for label in labels:
        pos = upper.find(label)
        if pos >= 0:
            return prompt[pos + len(label):].strip()
    return ""


def diagnose_python_code(code: str) -> str:
    """Diagnose the exact supplied Python code using the Python parser."""
    code = (code or "").replace("```python", "").replace("```py", "").replace("```", "").strip()
    if not code:
        return "### Diagnosis\nPlease paste Python code or upload a clearer screenshot."

    try:
        compile(code, "<student_code>", "exec")
        return (
            "### Diagnosis\n"
            "✅ No Python syntax error was found in the supplied code.\n\n"
            "The problem may be a runtime or logic error. Run the code and share "
            "the complete traceback for deeper diagnosis."
        )
    except SyntaxError as exc:
        lines = code.splitlines()
        line_no = exc.lineno or 0
        col_no = exc.offset or 0
        bad_line = lines[line_no - 1] if 0 < line_no <= len(lines) else ""
        previous = lines[line_no - 2] if line_no > 1 and line_no - 2 < len(lines) else ""
        msg = exc.msg or "invalid syntax"

        if "expected ':'" in msg:
            cause = "A colon (:) is missing after if, elif, else, for, while, def, class, try, or except."
        elif "unterminated string" in msg:
            cause = "A string is missing its closing quote. Check single and double quotes."
        elif "was never closed" in msg:
            cause = "A bracket, parenthesis, or brace was opened but not closed."
        elif "unexpected indent" in msg:
            cause = "The indentation is incorrect. Use consistent four-space indentation."
        elif "expected an indented block" in msg:
            cause = "Python expects an indented statement after a line ending with a colon."
        else:
            cause = "Python cannot parse this statement. Check the indicated line and the line before it."

        return (
            "### Diagnosis\n"
            f"❌ **{type(exc).__name__}: {msg}**\n\n"
            f"**Line:** {line_no}  \n**Column:** {col_no}\n\n"
            f"**Cause:** {cause}\n\n"
            "### Line reported by Python\n"
            f"```python\n{bad_line}\n```\n\n"
            "### Previous line\n"
            f"```python\n{previous}\n```\n\n"
            "### Supplied code\n"
            f"```python\n{code}\n```\n\n"
            "⚠️ The code above is the actual code that was checked; no unrelated example was inserted."
        )


def _demo_generate(prompt: str) -> str:
    p = prompt.lower()
    code, _ = extract_code(prompt)
    if code:
        lang = _guess_lang(code)
        if "line by line" in p:
            return demo_line(code, lang)
        if "summary" in p:
            return demo_summary(code, lang)
        return demo_explain(code, lang)

    extracted = _extract_code_from_prompt(prompt)
    if extracted and ("diagnos" in p or "syntax" in p or "error" in p or "debug" in p):
        return diagnose_python_code(extracted)

    for keys, ans in CHAT_KB:
        if any(k in p for k in keys):
            return ans
    for e in ERROR_FIXES:
        if e["key"].lower() in p and not extracted:
            return e["answer"]
    if "write" in p or "generate" in p or "program" in p:
        # Demo mode must never pretend an unrelated sample solves the user's goal.
        return (
            "AI code generation is unavailable in Demo mode. "
            "Open Settings → AI Model Settings, select API or Local mode, "
            "and configure a working model."
        )
    return (
        "I'm your AI Coding Mentor (offline mode). Paste code, provide the complete "
        "error traceback, or upload a screenshot for diagnosis."
    )


def ai_call(kind: str, prompt: str, mt: int = 700, raise_errors: bool = False) -> str:
    """Call the configured model; never silently substitute unrelated code on failure."""
    model_id = GENERAL_MODEL if kind == "general" else CODER_MODEL
    sysmsg = SYSTEM_GENERAL if kind == "general" else SYSTEM_CODER

    if ss.mode == "demo":
        return _demo_generate(prompt)

    try:
        if ss.mode == "local":
            result = _local_generate(model_id, sysmsg, prompt, mt)
        elif ss.mode == "api":
            result = _api_generate(model_id, sysmsg, prompt, mt)
        else:
            raise RuntimeError(f"Unknown AI mode: {ss.mode!r}")

        if not isinstance(result, str) or not result.strip():
            raise RuntimeError("The model returned an empty response.")
        return result.strip()
    except Exception as exc:
        if raise_errors:
            raise RuntimeError(
                f"AI model request failed ({ss.mode} mode): {type(exc).__name__}: {exc}"
            ) from exc
        st.error(
            f"AI model request failed ({ss.mode} mode): "
            f"{type(exc).__name__}: {exc}"
        )
        return ""

def editor_ai(mode: str, code: str, lang: str) -> str:
    # Explanations should be quick. Keep prompts focused and cap the model output.
    if ss.mode != "demo":
        prompts = {
            "explain": f"In simple beginner-friendly language, explain what this {lang} code does. Be concise.\n```\n{code[:12000]}\n```",
            "line": f"Briefly explain each meaningful line of this {lang} code. Skip blank lines.\n```\n{code[:12000]}\n```",
            "summary": f"Summarize this {lang} code in 2 short sentences.\n```\n{code[:12000]}\n```",
        }
        try:
            # Propagate local-model failures to this function so its immediate
            # built-in fallback can run. Without raise_errors=True, ai_call()
            # displays the error in Streamlit and returns an empty string,
            # which prevents this timeout handler from ever being reached.
            return ai_call("coder", prompts[mode], mt=300, raise_errors=True)
        except Exception as exc:
            # Do not leave the user waiting on a failed local inference request.
            # The built-in analyzer gives an immediate useful result for common code.
            if ss.mode == "local" and any(
                marker in str(exc).lower()
                for marker in ("timed out", "timeout", "read timed out")
            ):
                fallback = {
                    "explain": demo_explain,
                    "line": demo_line,
                    "summary": demo_summary,
                }[mode](code, lang)
                return (
                    fallback
                    + "\n\n---\n*Quick explanation shown because the local AI model took too long. "
                    "For AI-generated explanations, use a smaller Ollama model such as a 3B coder model.*"
                )
            raise
    if mode == "explain": return demo_explain(code, lang)
    if mode == "line":    return demo_line(code, lang)
    return demo_summary(code, lang)

# ----------------------------- IMAGE / ERROR ANALYSIS -----------------------------
@st.cache_resource(show_spinner=False)
def _ocr_warm():
    ocr_engine.extract_text(ocr_engine._BLANK_PNG)
    return True

def run_ocr(img_bytes: bytes):
    _ocr_warm()
    return ocr_engine.extract_text(img_bytes)

def _looks_like_traceback(text: str) -> bool:
    return bool(re.search(r"Traceback|[A-Za-z]*Error\b|Exception\b|SyntaxError", text))

def _match_error_fix(text: str) -> Optional[Dict[str, Any]]:
    for e in ERROR_FIXES:
        if e["key"].lower() in text.lower():
            return e
    return None

def _offline_image_answer(ocr) -> str:
    text = (getattr(ocr, "text", "") or "").strip()
    engine = getattr(ocr, "engine", "OCR")
    confidence = getattr(ocr, "confidence", 0.0) or 0.0
    head = f"📷 **I read your screenshot** ({engine}"
    if confidence:
        head += f", {confidence * 100:.0f}% confidence"
    head += ")\n\n**Text extracted from your screenshot:**\n```text\n" + text + "\n```\n\n"

    if not text:
        return head + "I could not read any text. Please upload a clearer screenshot."

    # Diagnose the actual OCR text first. Never use a hardcoded example here.
    if any(token in text for token in ("def ", "print(", "if ", "for ", "while ", "import ", "Traceback", "Error", "SyntaxError")):
        return head + diagnose_python_code(text)

    return head + (
        "I can read the screenshot, but I could not identify complete Python code. "
        "Please crop the code area or paste the code directly into Quick Error Diagnosis."
    )


def vision_analyze(img_bytes: bytes) -> str:
    ocr = run_ocr(img_bytes)
    if not ocr.ok:
        meta = "image"
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(img_bytes))
            meta = f"{img.format or 'IMAGE'} · {img.size[0]}×{img.size[1]}px"
        except Exception:
            pass
        return (
            f"📷 Screenshot received ({meta}), but I couldn't read any text from it.\n"
            "Tips: crop to just the code or error, avoid blurry photos, and make sure the text is large."
        )

    ss.last_ocr = ocr.text
    if ss.mode in ("api", "local"):
        try:
            prompt = (
                "You are a careful coding debugger. Use ONLY the code and traceback below. "
                "Do not invent an example. Identify the exact error, explain it simply, "
                "and provide corrected complete code only when enough code is available.\n\n"
                f"OCR TEXT:\n```text\n{ocr.text}\n```"
            )
            reply = ai_call("coder", prompt)
            return f"🧠 **Read via {ocr.engine}:**\n```text\n{ocr.text}\n```\n\n{reply}"
        except Exception as exc:
            st.warning(f"AI screenshot diagnosis failed; using parser: {exc}")

    return _offline_image_answer(ocr)

# ----------------------------- HELPERS -----------------------------
def parse_quiz_json(text: str) -> Optional[Dict[str, Any]]:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        if d.get("question") and isinstance(d.get("options"), list) and len(d["options"]) >= 2:
            ans = d.get("answer", 0)
            if isinstance(ans, str):
                ans = d["options"].index(ans) if ans in d["options"] else 0
            return dict(q=d["question"], o=d["options"], a=int(ans))
    except Exception:
        pass
    return None

def extract_code(text: str) -> Tuple[Optional[str], str]:
    """Extract source from fenced or plain LLM output without leaking prose."""
    text = (text or "").replace("\r\n", "\n").strip()
    patterns = [
        r"```[ \t]*(?:python|py|c|cpp|c\+\+|java|javascript|js|typescript|ts)?[ \t]*\n(.*?)```",
        r"```[ \t]*\n(.*?)```",
    ]
    for pattern in patterns:
        m = re.search(pattern, text, flags=re.I | re.S)
        if m:
            return m.group(1).strip(), (text[:m.start()] + text[m.end():]).strip()
    return None, text

# ----------------------------- EXECUTION -----------------------------
def run_python_native(code: str, stdin_text: str) -> Tuple[str, str]:
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(code)
        path = f.name
    try:
        p = subprocess.run(
            [sys.executable, path],
            capture_output=True, text=True, input=stdin_text, timeout=5,
        )
        out, err = p.stdout, p.stderr
        if err and "Error" in err:
            return out, err
        return out or "(no output)", ""
    except subprocess.TimeoutExpired:
        return "", "⏱ Time limit exceeded (5 s)"
    except Exception as e:
        return "", f"Execution Error: {str(e)}"
    finally:
        try: os.unlink(path)
        except: pass

def simulate_output(code: str, lang: str, stdin_text: str = "") -> str:
    lines = []
    def clean_fmt(s: str) -> str:
        return re.sub(r'%[dfscu]', '<val>', s).replace(r'\n', '').replace(r'\t', '    ')
    if lang == "C":
        for m in re.finditer(r'printf\s*\(\s*"([^"]*)"', code):
            lines.append(clean_fmt(m.group(1)))
    elif lang == "C++":
        for m in re.finditer(r'(?:std::)?cout\s*<<\s*"([^"]*)"', code):
            lines.append(clean_fmt(m.group(1)))
        for m in re.finditer(r'cout\s*<<\s*([a-zA-Z0-9_]+)', code):
            lines.append(f"<{m.group(1)}>")
    elif lang == "Java":
        for m in re.finditer(r'System\.out\.println\s*\(\s*"([^"]*)"', code):
            lines.append(m.group(1))
        for m in re.finditer(r'System\.out\.println\s*\(\s*([a-zA-Z0-9_+\-*/\s]+)\s*\)', code):
            try:
                lines.append(str(eval(m.group(1))))
            except:
                lines.append(f"<{m.group(1).strip()}>")
    elif lang == "JavaScript":
        for m in re.finditer(r'console\.log\s*\(\s*"([^"]*)"', code):
            lines.append(m.group(1))
        for m in re.finditer(r'console\.log\s*\(\s*([a-zA-Z0-9_+\-*/\s]+)\s*\)', code):
            lines.append(f"<{m.group(1).strip()}>")
    if not lines:
        return "Code parsed successfully. No standard print statements detected."
    return "\n".join(lines)

exe_ext = ".exe" if platform.system() == "Windows" else ""

def run_c(code: str, stdin_text: str) -> Tuple[str, str]:
    with tempfile.TemporaryDirectory() as tmpdir:
        src = os.path.join(tmpdir, "main.c")
        exe = os.path.join(tmpdir, f"main{exe_ext}")
        with open(src, "w", encoding="utf-8") as f:
            f.write(code)
        try:
            comp = subprocess.run(["gcc", src, "-o", exe], capture_output=True, text=True, timeout=10)
            if comp.returncode != 0:
                return "", comp.stderr
            p = subprocess.run([exe], capture_output=True, text=True, input=stdin_text, timeout=10, cwd=tmpdir)
            return p.stdout, p.stderr
        except FileNotFoundError:
            return "", "GCC compiler not found locally. Please install gcc."
        except subprocess.TimeoutExpired:
            return "", "⏱ Time limit exceeded (10 s)"
        except Exception as e:
            return "", f"Execution Error: {str(e)}"

def run_cpp(code: str, stdin_text: str) -> Tuple[str, str]:
    with tempfile.TemporaryDirectory() as tmpdir:
        src = os.path.join(tmpdir, "main.cpp")
        exe = os.path.join(tmpdir, f"main{exe_ext}")
        with open(src, "w", encoding="utf-8") as f:
            f.write(code)
        try:
            comp = subprocess.run(["g++", src, "-o", exe], capture_output=True, text=True, timeout=10)
            if comp.returncode != 0:
                return "", comp.stderr
            p = subprocess.run([exe], capture_output=True, text=True, input=stdin_text, timeout=10, cwd=tmpdir)
            return p.stdout, p.stderr
        except FileNotFoundError:
            return "", "G++ compiler not found locally. Please install g++."
        except subprocess.TimeoutExpired:
            return "", "⏱ Time limit exceeded (10 s)"
        except Exception as e:
            return "", f"Execution Error: {str(e)}"

def run_java(code: str, stdin_text: str) -> Tuple[str, str]:
    with tempfile.TemporaryDirectory() as tmpdir:
        main_match = re.search(r"public\s+class\s+(\w+).*?public\s+static\s+void\s+main", code, re.DOTALL)
        if main_match:
            class_name = main_match.group(1)
        else:
            match = re.search(r"(?:public\s+)?class\s+(\w+)", code)
            class_name = match.group(1) if match else "Main"
        code = re.sub(r"\bclass\s+" + class_name, f"public class {class_name}", code, count=1)
        src = os.path.join(tmpdir, f"{class_name}.java")
        with open(src, "w", encoding="utf-8") as f:
            f.write(code)
        try:
            comp = subprocess.run(["javac", src], capture_output=True, text=True, timeout=10, cwd=tmpdir)
            if comp.returncode != 0:
                return "", comp.stderr
            p = subprocess.run(["java", "-cp", tmpdir, class_name], capture_output=True, text=True, input=stdin_text, timeout=10)
            return p.stdout, p.stderr
        except FileNotFoundError:
            return "", "Java (javac/java) not found locally. Please install JDK."
        except subprocess.TimeoutExpired:
            return "", "⏱ Time limit exceeded (10 s)"
        except Exception as e:
            return "", f"Execution Error: {str(e)}"

def run_js(code: str, stdin_text: str) -> Tuple[str, str]:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(code)
        path = f.name
    try:
        p = subprocess.run(["node", path], capture_output=True, text=True, input=stdin_text, timeout=10)
        return p.stdout, p.stderr
    except FileNotFoundError:
        return "", "Node.js not found locally. Please install node."
    except subprocess.TimeoutExpired:
        return "", "⏱ Time limit exceeded (10 s)"
    except Exception as e:
        return "", f"Execution Error: {str(e)}"
    finally:
        try: os.unlink(path)
        except: pass

def run_code(code: str, language: str, stdin_text: str = "") -> Tuple[str, str]:
    if language == "Python":
        return run_python_native(code, stdin_text)
    runners = {"C": run_c, "C++": run_cpp, "Java": run_java, "JavaScript": run_js}
    runner = runners.get(language)
    if runner:
        out, err = runner(code, stdin_text)
        if out or (err and "not found" not in err.lower() and "execution error" not in err.lower() and "timeout" not in err.lower()):
            return out, err
    sim_out = simulate_output(code, language, stdin_text)
    explanation = demo_summary(code, language)
    mock_msg = f"**🧪 Simulation Mode** — `{language}`\n"
    mock_msg += f"🧠 **Code Analysis:** {explanation}\n"
    mock_msg += f"💻 **Simulated Output:**\n```\n{sim_out}\n```\n"
    mock_msg += f"💡 Install `{language.lower()}` locally for true execution."
    return mock_msg, ""

def yt(vid: str, h: int = 330):
    components.html(
        f"<iframe width='100%' height='{h}' src='https://www.youtube.com/embed/{vid}' "
        f"title='YouTube video' frameborder='0' allowfullscreen></iframe>",
        height=h+6,
    )

# ----------------------------- CERTIFICATES -----------------------------
UNIT_CERT_CSS = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
html, body {
width: 100%; min-height: 100%; margin: 0;
}
body {
font-family: "Segoe UI", Arial, sans-serif;
background:
radial-gradient(circle at 18% 15%, rgba(46,108,255,.18), transparent 30%),
radial-gradient(circle at 82% 85%, rgba(161,39,205,.20), transparent 32%),
linear-gradient(135deg,#05061b 0%,#090a2b 48%,#12082c 100%);
display: flex;
justify-content: center;
align-items: center;
padding: 34px;
color: #fff;
overflow: hidden;
}
.cert {
position: relative;
width: 1120px;
min-height: 720px;
max-width: 100%;
padding: 64px 76px 54px;
text-align: center;
background:
linear-gradient(135deg,rgba(31,35,92,.94),rgba(49,35,105,.88));
border: 2px solid rgba(125,122,255,.55);
border-radius: 28px;
box-shadow:
0 28px 70px rgba(0,0,0,.48),
0 0 0 10px rgba(125,122,255,.06),
inset 0 1px 0 rgba(255,255,255,.16);
overflow: hidden;
}
.cert::before {
content:"";
position:absolute;
inset:20px;
border:2px dashed rgba(125,122,255,.38);
border-radius:20px;
pointer-events:none;
}
.cert::after {
content:"";
position:absolute;
width:300px;height:300px;
right:-145px;bottom:-150px;
border:2px solid rgba(125,122,255,.18);
border-radius:50%;
box-shadow:0 0 0 42px rgba(125,122,255,.035),0 0 0 84px rgba(125,122,255,.02);
pointer-events:none;
}
.cert h1 {
position:relative; z-index:2;
margin:0 0 8px;
font-size:40px;
font-weight:900;
letter-spacing:3px;
color:#fff;
text-shadow:0 3px 12px rgba(0,0,0,.35);
}
.cert h2 {
position:relative; z-index:2;
margin:0 0 30px;
font-size:17px;
font-weight:800;
letter-spacing:5px;
text-transform:uppercase;
color:#d9d7ff;
}
.cert h3 {
position:relative; z-index:2;
margin:14px 0;
font-size:34px;
font-weight:900;
color:#fff;
}
.cert p {
position:relative; z-index:2;
margin:12px 0;
font-size:17px;
line-height:1.55;
color:#e8e7ff;
}
.cert .student-name {
position:relative; z-index:2;
display:inline-block;
min-width:55%;
margin:18px 0 12px;
padding:10px 34px 14px;
font-size:43px;
font-weight:900;
color:#fff;
border-top:2px solid rgba(125,122,255,.55);
border-bottom:2px solid rgba(125,122,255,.55);
text-shadow:0 4px 14px rgba(0,0,0,.35);
}
.cert .score-badge {
position:relative; z-index:2;
display:inline-block;
margin:22px 0;
padding:12px 32px;
border-radius:30px;
background:linear-gradient(135deg,rgba(125,122,255,.35),rgba(161,39,205,.25));
border:1.5px solid rgba(170,165,255,.62);
box-shadow:0 10px 24px rgba(0,0,0,.22),inset 0 1px 0 rgba(255,255,255,.14);
font-size:20px;
font-weight:900;
color:#fff;
}
.cert .footer {
position:absolute;
z-index:3;
left:76px; right:76px; bottom:34px;
padding-top:14px;
border-top:1px solid rgba(125,122,255,.34);
display:flex;
justify-content:space-between;
align-items:center;
gap:18px;
flex-wrap:wrap;
font-size:13px;
color:#c9c7e8;
}
.cert .seal {
position:absolute;
z-index:3;
top:42px; right:62px;
width:86px; height:86px;
border-radius:50%;
display:flex;
align-items:center; justify-content:center;
background:linear-gradient(135deg,rgba(125,122,255,.38),rgba(161,39,205,.30));
border:2px solid rgba(170,165,255,.65);
box-shadow:0 10px 24px rgba(0,0,0,.24),inset 0 1px 0 rgba(255,255,255,.18);
font-size:32px;
}
@media print {
body {
background:#090a2b;
-webkit-print-color-adjust:exact;
print-color-adjust:exact;
}
.cert {
box-shadow:none;
-webkit-print-color-adjust:exact;
print-color-adjust:exact;
}
}
"""
QUIZ_CERT_CSS = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
html, body { width:100%; min-height:100%; margin:0; }
body {
font-family:"Segoe UI",Arial,sans-serif;
background:
radial-gradient(circle at 18% 15%,rgba(46,108,255,.18),transparent 30%),
radial-gradient(circle at 82% 85%,rgba(161,39,205,.20),transparent 32%),
linear-gradient(135deg,#05061b 0%,#090a2b 48%,#12082c 100%);
display:flex;
justify-content:center;
align-items:center;
padding:34px;
color:#fff;
overflow:hidden;
}
.quiz-cert {
width:1120px;
min-height:720px;
position:relative;
text-align:center;
padding:62px 76px 54px;
border-radius:30px;
background:
linear-gradient(135deg,rgba(31,35,92,.94),rgba(49,35,105,.88));
border:2px solid rgba(125,122,255,.55);
box-shadow:
0 28px 70px rgba(0,0,0,.48),
0 0 0 10px rgba(125,122,255,.06),
inset 0 1px 0 rgba(255,255,255,.16);
overflow:hidden;
}
.quiz-cert::before {
content:"";
position:absolute; inset:20px;
border:2px dashed rgba(125,122,255,.38);
border-radius:22px;
pointer-events:none;
}
.quiz-cert::after {
content:"";
position:absolute;
width:300px;height:300px;
right:-145px;bottom:-150px;
border:2px solid rgba(125,122,255,.18);
border-radius:50%;
box-shadow:0 0 0 42px rgba(125,122,255,.035),0 0 0 84px rgba(125,122,255,.02);
pointer-events:none;
}
.quiz-cert .top-glow {
position:absolute;
width:280px;height:280px;
left:-155px;top:-155px;
border-radius:50%;
border:2px solid rgba(46,108,255,.15);
box-shadow:0 0 0 42px rgba(46,108,255,.025);
}
.brand {
position:relative;z-index:2;
margin-top:4px;
font-size:34px;font-weight:900;letter-spacing:3px;
color:#fff;
text-shadow:0 4px 12px rgba(0,0,0,.35);
}
.brand-sub {
position:relative;z-index:2;
margin-top:8px;
font-size:12px;font-weight:800;letter-spacing:4px;
text-transform:uppercase;color:#c9c7e8;
}
.title {
position:relative;z-index:2;
margin:28px 0 2px;
font-family:Georgia,"Times New Roman",serif;
font-size:54px;font-weight:700;letter-spacing:4px;
text-transform:uppercase;color:#fff;
text-shadow:0 4px 14px rgba(0,0,0,.30);
}
.subtitle {
position:relative;z-index:2;
font-size:15px;font-weight:800;letter-spacing:5px;
text-transform:uppercase;color:#d9d7ff;
}
.presented {
position:relative;z-index:2;
margin-top:26px;font-size:16px;color:#e8e7ff;
}
.name {
position:relative;z-index:2;
margin:9px auto 10px;padding:4px 32px 10px;
display:inline-block;min-width:500px;
font-size:42px;font-weight:900;color:#fff;
text-shadow:0 4px 12px rgba(0,0,0,.35);
border-top:2px solid rgba(125,122,255,.55);
border-bottom:2px solid rgba(125,122,255,.55);
}
.completion {
position:relative;z-index:2;
margin-top:12px;font-size:16px;color:#e8e7ff;
}
.course {
position:relative;z-index:2;
margin:9px auto 4px;max-width:850px;
font-size:29px;line-height:1.18;font-weight:900;color:#fff;
text-shadow:0 4px 12px rgba(0,0,0,.35);
}
.meta {
position:relative;z-index:2;
display:flex;justify-content:center;gap:18px;
margin:22px auto 8px;
}
.badge {
min-width:175px;padding:10px 22px;border-radius:30px;
background:linear-gradient(135deg,rgba(125,122,255,.30),rgba(161,39,205,.20));
border:1.5px solid rgba(170,165,255,.62);
box-shadow:0 8px 20px rgba(0,0,0,.20),inset 0 1px 0 rgba(255,255,255,.14);
color:#fff;font-weight:800;
}
.badge span { display:inline-block;margin-top:4px;font-size:16px;font-weight:900; }
.score { font-size:23px !important;color:#f3efff; }
.seal {
position:absolute;z-index:3;top:42px;right:62px;
width:86px;height:86px;border-radius:50%;
display:flex;align-items:center;justify-content:center;
background:linear-gradient(135deg,rgba(125,122,255,.38),rgba(161,39,205,.30));
border:2px solid rgba(170,165,255,.65);
box-shadow:0 10px 24px rgba(0,0,0,.24),inset 0 1px 0 rgba(255,255,255,.18);
color:#fff;font-size:14px;font-weight:900;letter-spacing:1px;line-height:1.25;
}
.footer {
position:absolute;z-index:3;left:76px;right:76px;bottom:34px;
border-top:1px solid rgba(125,122,255,.34);padding-top:13px;
display:flex;justify-content:space-between;align-items:center;gap:18px;
font-size:12px;color:#c9c7e8;
}
.footer span { white-space:nowrap; }
@media print {
body {
background:#090a2b;
-webkit-print-color-adjust:exact;
print-color-adjust:exact;
}
.quiz-cert {
box-shadow:none;
-webkit-print-color-adjust:exact;
print-color-adjust:exact;
}
}
"""
def _esc(value: Any) -> str:
    import html as h
    return h.escape(str(value))

def cert_html(c: Dict[str, Any]) -> str:
    cert_type = str(c.get("cert_type") or "unit").lower()
    difficulty = str(c.get("difficulty") or "").strip()
    language = str(c.get("language") or "").strip()
    cert_id = int(c.get("id") or 0)
    if cert_type == "quiz":
        level = difficulty if difficulty else "Quiz"
        body = f"""
        <div class="quiz-cert">
            <div class="top-glow"></div>
            <div class="seal">🏆<br><span style="font-size:9px;">AI MENTOR</span></div>
            <div class="brand">🤖 AI CODING MENTOR</div>
            <div class="brand-sub">Professional Skills Certification Division</div>
            <div class="title">Certificate</div>
            <div class="subtitle">of Quiz Achievement</div>
            <div class="presented">This certificate is proudly presented to</div>
            <div class="name">{_esc(c.get('user_name', 'Student'))}</div>
            <div class="completion">
                for successfully completing the
                <strong>{_esc(level)} Level</strong> assessment in
            </div>
            <div class="course">{_esc(c.get('course', 'Programming Quiz'))}</div>
            <div class="meta">
                <div class="badge">LANGUAGE<br><span>{_esc(language or 'Programming')}</span></div>
                <div class="badge">LEVEL<br><span>{_esc(level)}</span></div>
                <div class="badge">RESULT<br><span class="score">{float(c.get('accuracy') or 0):.0f}%</span></div>
            </div>
            <div class="footer">
                <span>Issued: {_esc(c.get('date', ''))}</span>
                <span>Certificate ID: ACM-Q-{cert_id:06d}</span>
                <span>Issued by AI Coding Mentor</span>
            </div>
        </div>
        """
        return f"<html><head><meta charset='utf-8'><style>{QUIZ_CERT_CSS}</style></head><body>{body}</body></html>"
    # Unit certificate — original/default certificate concept retained.
    body = f"""
    <div class="cert">
        <div class="seal"></div>
        <h1> AI CODING MENTOR</h1>
        <h2>Certificate of Achievement</h2>
        <p>This certifies that</p>
        <div class="student-name">{_esc(c.get('user_name', 'Student'))}</div>
        <p>has successfully completed</p>
        <h3>{_esc(c.get('course', 'Learning Unit'))}</h3>
        <div class="score-badge">⭐ Unit Score: {float(c.get('accuracy') or 0):.0f}%</div>
        <p>For successful completion of the learning unit and assessment.</p>
        <div class="footer">
            <span>{_esc(c.get('date', ''))}</span>
            <span>🔖 Unit Certificate ID: U-{cert_id:05d}</span>
            <span>🏅 AI Coding Mentor</span>
        </div>
    </div>
    """
    return f"<html><head><meta charset='utf-8'><style>{UNIT_CERT_CSS}</style></head><body>{body}</body></html>"

def fmt_bubble(text: str) -> str:
    import html as h
    parts = re.split(r"```", text)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            lines = part.split("\n")
            if lines and lines[0].strip().isalpha() and len(lines[0].strip()) < 12:
                part = "\n".join(lines[1:])
            out.append(f"<div class='bcode'>{h.escape(part.strip())}</div>")
        else:
            out.append(h.escape(part).replace("\n", "<br>"))
    return "".join(out)

# ----------------------------- SPLASH -----------------------------
SPLASH_HTML = """
<style>
body{margin:0;background:transparent;font-family:'Segoe UI',Arial,sans-serif}
.sp-card{
max-width:600px;margin:0 auto;border-radius:28px;padding:36px 26px 24px;text-align:center;
position:relative;overflow:hidden;
background: rgba(255,255,255,.12);
backdrop-filter: blur(24px) saturate(180%);
-webkit-backdrop-filter: blur(24px) saturate(180%);
border: 1px solid rgba(255,255,255,.3);
box-shadow: 0 20px 60px rgba(31,38,135,.35), inset 0 1px 0 rgba(255,255,255,.45);
}
.star{position:absolute;width:3px;height:3px;border-radius:50%;background:#ffffff;opacity:.8;animation:tw 2.8s ease-in-out infinite}
.chip{position:absolute;padding:8px 12px;border-radius:12px;font-family:Consolas,monospace;font-weight:700;color:#fff;
background: rgba(255,255,255,.2);backdrop-filter: blur(10px);-webkit-backdrop-filter: blur(10px);
border:1px solid rgba(255,255,255,.35);box-shadow:0 0 18px rgba(255,255,255,.35);animation:drift 4.5s ease-in-out infinite}
.c1{top:64px;left:7%}.c2{top:180px;right:6%;animation-delay:1.2s}.c3{top:300px;left:10%;animation-delay:2.1s}
.robo-wrap{transform:scale(1.3);transform-origin:50% 0;height:236px;margin-top:6px}
.robot{width:170px;height:180px;margin:6px auto 0;position:relative;animation:float 3.2s ease-in-out infinite}
.antenna{width:4px;height:16px;background:rgba(255,255,255,.6);margin:0 auto;border-radius:2px;position:relative}
.antenna i{position:absolute;top:-11px;left:-5px;width:14px;height:14px;border-radius:50%;
background:radial-gradient(circle at 35% 35%,#ffffff,#6ea8ff);box-shadow:0 0 16px #6ea8ff;animation:pulse 1.6s infinite}
.head{width:116px;height:82px;margin:2px auto 0;position:relative;border-radius:36px;
background:linear-gradient(180deg,rgba(255,255,255,.9),rgba(200,215,255,.8));
box-shadow:0 6px 24px rgba(31,38,135,.35),0 0 30px rgba(255,255,255,.4)}
.eye{position:absolute;top:30px;width:15px;height:20px;border-radius:50%;background:#1e88ff;
box-shadow:0 0 12px #1e88ff,0 0 26px rgba(30,136,255,.7);animation:blink 4.2s infinite}
.eye.l{left:30px}.eye.r{right:30px}
.mouth{position:absolute;bottom:15px;left:50%;transform:translateX(-50%);width:24px;height:10px;
border-bottom:3px solid #4f6bff;border-radius:0 0 14px 14px}
.pod{position:absolute;top:32px;width:14px;height:22px;border-radius:8px;
background:linear-gradient(180deg,#ffffff,#cfe2ff);box-shadow:0 0 10px rgba(255,255,255,.5)}
.pod.l{left:-8px}.pod.r{right:-8px}
.torso{width:84px;height:58px;margin:8px auto 0;position:relative;border-radius:24px;
background:linear-gradient(180deg,rgba(255,255,255,.95),rgba(220,230,255,.85));
box-shadow:0 6px 20px rgba(31,38,135,.3)}
.chest{position:absolute;top:16px;left:50%;transform:translateX(-50%);width:20px;height:20px;border-radius:50%;
background:radial-gradient(circle at 35% 35%,#ffffff,#1e56d6);box-shadow:0 0 14px #1e56d6;animation:pulse 2.2s infinite}
.arm{position:absolute;top:96px;width:16px;height:46px;border-radius:10px;
background:linear-gradient(180deg,#ffffff,#eaf2ff);box-shadow:0 4px 10px rgba(31,38,135,.25)}
.arm.l{left:22px;transform-origin:50% 8%;animation:wave 2.6s ease-in-out infinite}
.arm.r{right:22px;transform:rotate(-8deg)}
.shadow{width:150px;height:16px;margin:10px auto 0;border-radius:50%;
background:rgba(0,0,0,.25);filter:blur(6px);animation:squash 3.2s ease-in-out infinite}
.sp-title{margin:14px 0 4px;font-size:2.2rem;font-weight:900;color:#ffffff;
text-shadow: 0 2px 8px rgba(31,38,135,.35)}
.sp-title b{
background:linear-gradient(90deg,#ffffff,#cfe2ff);
-webkit-background-clip:text;background-clip:text;color:transparent;
}
.sp-sub{margin:0;color:#f0f0ff;font-size:.98rem;text-shadow:0 1px 3px rgba(0,0,0,.2)}
.dots{margin:12px auto 2px;height:12px}
.dots i{display:inline-block;width:8px;height:8px;margin:0 3px;border-radius:50%;
background:rgba(255,255,255,.9);box-shadow:0 0 8px rgba(255,255,255,.8);animation:dot 1.2s infinite}
.dots i:nth-child(2){animation-delay:.2s}.dots i:nth-child(3){animation-delay:.4s}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-12px)}}
@keyframes blink{0%,90%,100%{transform:scaleY(1)}94%{transform:scaleY(.12)}}
@keyframes pulse{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.25);opacity:.75}}
@keyframes wave{0%,100%{transform:rotate(14deg)}50%{transform:rotate(-16deg)}}
@keyframes squash{0%,100%{transform:scaleX(1);opacity:.5}50%{transform:scaleX(.78);opacity:.32}}
@keyframes drift{0%,100%{transform:translateY(0) rotate(-3deg)}50%{transform:translateY(-14px) rotate(4deg)}}
@keyframes tw{0%,100%{opacity:.15}50%{opacity:.9}}
@keyframes dot{0%,100%{transform:translateY(0);opacity:.5}50%{transform:translateY(-6px);opacity:1}}
</style>
<div class="sp-card">
<i class="star" style="top:12%;left:16%"></i><i class="star" style="top:8%;left:70%;animation-delay:.7s"></i>
<i class="star" style="top:26%;left:88%;animation-delay:1.4s"></i><i class="star" style="top:38%;left:6%;animation-delay:2s"></i>
<i class="star" style="top:55%;left:92%;animation-delay:.4s"></i><i class="star" style="top:70%;left:10%;animation-delay:1.1s"></i>
<div class="chip c1">&lt;/&gt;</div><div class="chip c2">{ }</div><div class="chip c3">#</div>
<div class="robo-wrap">
<div class="robot">
<div class="antenna"><i></i></div>
<div class="head"><div class="pod l"></div><div class="pod r"></div>
<div class="eye l"></div><div class="eye r"></div><div class="mouth"></div></div>
<div class="torso"><div class="chest"></div></div>
<div class="arm l"></div><div class="arm r"></div>
</div>
</div>
<div class="shadow"></div>
<h1 class="sp-title"><b>AI</b> Coding Mentor</h1>
<p class="sp-sub">Your Personal AI Companion<br>for Coding Success</p>
<div class="dots"><i></i><i></i><i></i></div>
</div>
"""

# ----------------------------- AUTH PAGES -----------------------------
def theme_settings():
    st.markdown("### 🎨 Appearance")
    theme = st.radio(
        "Choose Theme",
        [" Old Theme", "💜 New Theme"],
        index=0 if ss.theme == "Old Theme" else 1,
        key="theme_selector",
    )
    new_theme = "Old Theme" if "Old Theme" in theme else "New Theme"
    if new_theme != ss.theme:
        ss.theme = new_theme
        st.rerun()
    st.checkbox("🔠 Large Font", value=ss.large_font, key="large_font")
    if ss.theme == "Old Theme":
        st.markdown("""
        <style>
        .stApp {
        background:
        radial-gradient(circle at 78% 12%, rgba(94,44,201,.30), transparent 34%),
        radial-gradient(circle at 98% 60%, rgba(42,71,190,.20), transparent 28%),
        linear-gradient(135deg, #05061b 0%, #090a2b 48%, #12082c 100%) !important;
        background-attachment: fixed !important;
        }
        section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(10,11,43,.98), rgba(9,8,34,.98)) !important;
        border-right: 1px solid rgba(122,114,255,.35) !important;
        }
        </style>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <style>
        .stApp {
        background:
        radial-gradient(circle at 10% 10%, rgba(124,58,237,.35), transparent 30%),
        radial-gradient(circle at 90% 20%, rgba(37,99,235,.30), transparent 30%),
        radial-gradient(circle at 50% 100%, rgba(236,72,153,.18), transparent 35%),
        linear-gradient(135deg, #07051a 0%, #11103a 45%, #1c0d35 100%) !important;
        background-attachment: fixed !important;
        }
        section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(20,15,55,.96), rgba(10,8,35,.98)) !important;
        border-right: 1px solid rgba(168,85,247,.45) !important;
        box-shadow: 10px 0 45px rgba(0,0,0,.35) !important;
        }
        div[data-testid="stMetric"],
        div[data-testid="stExpander"],
        .custom-card {
        background: rgba(255,255,255,.07) !important;
        backdrop-filter: blur(18px) saturate(160%) !important;
        -webkit-backdrop-filter: blur(18px) saturate(160%) !important;
        border: 1px solid rgba(255,255,255,.15) !important;
        border-radius: 18px !important;
        box-shadow: 0 12px 40px rgba(0,0,0,.20) !important;
        }
        .stButton > button {
        border-radius: 12px !important;
        border: 1px solid rgba(168,85,247,.40) !important;
        background: linear-gradient(135deg, rgba(124,58,237,.75), rgba(37,99,235,.65)) !important;
        color: white !important;
        font-weight: 700 !important;
        transition: transform .2s ease, box-shadow .2s ease !important;
        }
        .stButton > button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 25px rgba(124,58,237,.35) !important;
        }
        </style>
        """, unsafe_allow_html=True)
    if ss.large_font:
        st.markdown("""
        <style>
        html, body, [class*="css"] {
        font-size: 26px !important;
        }
        .stMarkdown p, .stMarkdown li {
        font-size: 1.3rem !important;
        line-height: 1.6 !important;
        }
        .stMarkdown h1 { font-size: 2.5rem !important; }
        .stMarkdown h2 { font-size: 2.1rem !important; }
        .stMarkdown h3 { font-size: 1.7rem !important; }
        .stMarkdown h4 { font-size: 1.35rem !important; }
        .stButton > button,
        .stButton > button p,
        .stButton > button span,
        .stButton > button div[data-testid="stMarkdownContainer"],
        .stButton > button div[data-testid="stMarkdownContainer"] p {
        font-size: 2rem !important;
        font-weight: 850 !important;
        line-height: 1.25 !important;
        }
        .stButton > button {
        min-height: 88px !important;
        padding: 20px 32px !important;
        }
        .stSelectbox label,
        .stRadio label,
        .stCheckbox label,
        .stTextInput label,
        .stTextArea label {
        font-size: 1.05rem !important;
        }
        div[data-testid="stSelectbox"] [role="combobox"],
        div[data-testid="stSelectbox"] [role="combobox"] * {
        font-size: 1.35rem !important;
        }
        .stTabs [data-baseweb="tab"] { font-size: 1.05rem !important; }
        div[data-testid="stChatMessage"] p { font-size: 1.08rem !important; }
        </style>
        """, unsafe_allow_html=True)

def page_splash():
    components.html(SPLASH_HTML, height=470, scrolling=False)
    st.markdown("<div class='splash-btn-marker'></div>", unsafe_allow_html=True)
    if st.button("🚀 Get Started", type="primary", key="splash_start"):
        ss.page = "login"
        st.rerun()

def page_login():
    st.markdown("## 🤖 AI Coding Mentor — Welcome back!")
    with st.form("login"):
        name = st.text_input("Email or Name")
        pwd = st.text_input("Password", type="password")
        if st.form_submit_button("Login", type="primary"):
            if name.strip() == ADMIN_NAME and pwd == ADMIN_PASS:
                ss.user = dict(id=0, name="AIOT", email="admin@aiot.local", role="admin")
                ss.is_admin = True
                ss.page = "a_dashboard"
                st.rerun()
            row = q("SELECT * FROM users WHERE (email=? OR name=?) AND password=?",
            (name.strip(), name.strip(), pwd), True)
            if row:
                ss.user = row[0]
                ss.is_admin = False
                ss.language = row[0].get("language", "Python")
                ss.page = "dashboard"
                st.rerun()
            else:
                st.error("❌ Invalid credentials — please check your username/password, or Sign up below.")
    if st.button("Don't have an account? **Sign up**"):
        ss.page = "signup"
        st.rerun()

def page_signup():
    st.markdown("## Create Account — Join AI Coding Mentor today!")
    with st.form("signup"):
        name = st.text_input("Full Name")
        email = st.text_input("Email")
        p1 = st.text_input("Password", type="password")
        p2 = st.text_input("Confirm Password", type="password")
        if st.form_submit_button("Sign Up", type="primary"):
            if name and email and p1 and p1 == p2:
                try:
                    q("INSERT INTO users(name,email,password,created_at) VALUES(?,?,?,?)",
                    (name, email, p1, datetime.now().isoformat()))
                except sqlite3.IntegrityError:
                    st.error("⚠️ Email already exists. Please login instead.")
                    st.stop()
                row = q("SELECT * FROM users WHERE email=?", (email,), True)
                if row:
                    ss.user = row[0]
                    ss.is_admin = False
                    ss.page = "language"
                    st.rerun()
                else:
                    st.error("Failed to create account.")
            else:
                st.error("⚠️ Please fill all fields and ensure passwords match.")
    if st.button("Already have an account? **Login**"):
        ss.page = "login"
        st.rerun()

# ----------------------------- STUDENT PAGES -----------------------------
def page_dashboard():
    s = user_stats(ss.user["id"])
    st.markdown(
        f"""
        <div class="dashboard-greeting">
            <div class="hello"><span class="wave">👋</span>Hello, {html.escape(str(ss.user.get('name','Student')))}!</div>
            <div class="sub">Let's continue your coding journey today.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    kpis = [
        ("📋", "Quizzes Completed", s["quizzes"], "kpi-blue"),
        ("🎯", "Average Accuracy", f"{s['accuracy']}%", "kpi-cyan"),
        ("🔥", "Days Streak", s["streak"], "kpi-green"),
        ("🏆", "XP Points", s["xp"], "kpi-pink"),
    ]
    kcols = st.columns(4, gap="small")
    for col, (icon, label, value, cls) in zip(kcols, kpis):
        with col:
            st.markdown(
                f"""
                <div class="dash-kpi {cls}">
                    <div class="kpi-icon">{icon}</div>
                    <div>
                        <div class="kpi-label">{html.escape(label)}</div>
                        <div class="kpi-value">{html.escape(str(value))}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    st.markdown('<div class="dash-section"><span class="section-icon">🚀</span>Quick Actions</div>',
    unsafe_allow_html=True)
    a, b, c, d = st.columns(4, gap="small")
    with st.container():
        if a.button("🤖  Ask AI Mentor", use_container_width=True, key="dash_mentor"):
            ss.page = "mentor"
            st.rerun()
        if b.button("💻  Code Editor", use_container_width=True, key="dash_editor"):
            ss.page = "editor"
            st.rerun()
        if c.button("❓  Take Quiz", use_container_width=True, key="dash_quiz"):
            ss.page = "quiz"
            st.rerun()
        if d.button("  View Progress", use_container_width=True, key="dash_progress"):
            ss.page = "progress"
            st.rerun()
    done = unit_done_map(ss.user["id"], ss.language)
    total_u = len(CURRICULUM.get(ss.language, []))
    completed = len(done)
    pct = round(100 * completed / total_u) if total_u else 0
    st.markdown('<div class="dash-section"><span class="section-icon">📚</span>Continue Learning</div>',
    unsafe_allow_html=True)
    cc1, cc2 = st.columns([5.4, 1.1], gap="small")
    with cc1:
        st.markdown(
            f"""
            <div class="continue-card">
                <div style="flex:1;min-width:0;">
                    <div class="title">{html.escape(ss.language)} Learning Path — {completed}/{total_u} units completed</div>
                    <div class="progress-track"><div class="progress-fill" style="width:{pct}%"></div></div>
                </div>
                <div class="continue-percent">{pct}%</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with cc2:
        if st.button("Continue  →", type="primary", use_container_width=True, key="dash_continue"):
            ss.page = "learn"
            st.rerun()
    st.markdown('<div class="dash-section"><span class="section-icon">📈</span>Dashboard Analytics</div>',
    unsafe_allow_html=True)
    col1, col2 = st.columns(2, gap="small")
    with col1:
        st.markdown(f'<div class="analytics-title">📈 {html.escape(ss.language)} Accuracy Trend</div>',
        unsafe_allow_html=True)
        history = s.get("history", [])
        if not history:
            history = [81, 99, 79, 60, 99]
        accuracy_data = pd.DataFrame({
            "Quiz": [f"Q{i}" for i in range(1, len(history) + 1)],
            "Accuracy": history,
        })
        with st.container():
            bg_line_chart(
                accuracy_data.set_index("Quiz"),
                use_container_width=True,
                height=205,
                key="dash_accuracy_trend",
            )
    with col2:
        st.markdown(f'<div class="analytics-title"> XP Growth ({html.escape(ss.language)})</div>',
        unsafe_allow_html=True)
        xp_rows = q(
            "SELECT xp, date FROM quiz_results WHERE user_id=? ORDER BY date",
            (ss.user["id"],),
            True,
        )
        if xp_rows:
            xp_data = pd.DataFrame({
                "Date": [r["date"][:10] for r in xp_rows],
                "XP": [r["xp"] for r in xp_rows],
            })
        else:
            xp_data = pd.DataFrame({
                "Date": ["Sep 1, 2026"],
                "XP": [320],
            })
        bg_bar_chart(
            xp_data.set_index("Date"),
            use_container_width=True,
            height=205,
            key="dash_xp_growth",
        )
    col3, col4 = st.columns(2, gap="small")
    with col3:
        st.markdown('<div class="analytics-title">📊 Skills Performance Overview</div>',
        unsafe_allow_html=True)
        skills = list(s.get("skills", {}).keys())
        scores = list(s.get("skills", {}).values())
        if not skills:
            skills = ["Python (Advance)", "Python", "Python (Medium)"]
            scores = [84, 100, 100]
        skills_data = pd.DataFrame({"Skill": skills, "Score": scores})
        bg_bar_chart(
            skills_data.set_index("Skill"),
            use_container_width=True,
            height=205,
            key="dash_skills",
        )
    with col4:
        st.markdown('<div class="analytics-title"> Accuracy vs XP</div>',
        unsafe_allow_html=True)
        xp_rows = q(
            "SELECT xp, accuracy FROM quiz_results WHERE user_id=? ORDER BY id",
            (ss.user["id"],),
            True,
        )
        if xp_rows:
            scatter_data = pd.DataFrame({
                "XP": [r["xp"] for r in xp_rows],
                "Accuracy": [r["accuracy"] for r in xp_rows],
            })
        else:
            scatter_data = pd.DataFrame({
                "XP": [20, 40, 50, 160],
                "Accuracy": [165, 85, 105, 85],
            })
        bg_bar_chart(
            scatter_data.set_index("XP")[["Accuracy"]],
            use_container_width=True,
            height=205,
            key="dash_accuracy_xp",
        )

def page_language():
    st.markdown("### 🌐 Select Language\nChoose the programming language you want to learn — you'll get a step-by-step unit path with videos & quizzes")
    st.markdown("<div class='language-page-marker'></div>", unsafe_allow_html=True)
    cols = st.columns(5, gap="small")
    for i, (lang, (emo, desc)) in enumerate(LANGS.items()):
        with cols[i]:
            if st.button(f"{emo}  {lang}", use_container_width=True, key=f"lg_{lang}"):
                ss.language = lang
                ss.editor_code = EDITOR_SAMPLES[lang]
                q("UPDATE users SET language=? WHERE id=?", (lang, ss.user["id"]))
                ss.page = "learn"
                st.rerun()

def page_learn():
    lang = ss.language
    units = CURRICULUM.get(lang, [])
    done = unit_done_map(ss.user["id"], lang)
    next_idx = min([i for i in range(len(units)) if i not in done], default=None)
    st.markdown(f"### 🎓 {lang} Learning Path — step-by-step units")
    st.caption("📖 Lesson → 🎬 Video →  Example → ❓ Quiz (score ≥ 70% to unlock the next unit)")
    if units:
        st.progress(len(done) / len(units))
        if next_idx is None and units:
            st.success("🎉 All units completed! Take the language Quiz from the menu to earn your certificate.")
        for idx, u in enumerate(units):
            locked = (next_idx is not None) and (idx > next_idx)
            state = "✅" if idx in done else ("🔒" if locked else "")
            with st.expander(f"{state} Unit {idx+1}: {u['title']}", expanded=(idx == next_idx)):
                if locked:
                    st.caption("🔒 Finish the previous unit's quiz with ≥ 70% to unlock this unit.")
                    continue
                st.markdown(u["lesson"])
                st.markdown("#### 🎬 Watch")
                yt(u["video"])
                st.markdown("#### 💻 Example")
                st.code(u["code"], language=lang.lower())
                if st.button(f"▶ Run Example ({lang})", key=f"ru_{idx}"):
                    with st.spinner("Running..."):
                        out, err = run_code(u["code"], lang, "5")
                        st.code(out or err or "(no output)", language="text")
                if idx in done:
                    st.success(f"✅ Completed with {done[idx]:.0f}%")
                st.markdown("#### ❓ Unit Quiz")
                if st.button("Start Unit Quiz", key=f"uq_{idx}", type="primary"):
                    ss.quiz = dict(
                        qs=u["quiz"], i=0, answers=[None] * len(u["quiz"]),
                        topic=f"{lang} — Unit {idx+1}: {u['title']}",
                        unit_idx=idx, unit_lang=lang, back="learn",
                    )
                    ss.page = "quiz"
                    st.rerun()

@st.fragment
def page_editor():
    st.markdown("## 💻 Code Editor + AI Explanation")
    c1, c2, c3 = st.columns([5, 1, 1])
    lang = c1.selectbox(
        "Language",
        list(LANGS.keys()),
        index=list(LANGS.keys()).index(ss.language),
        key="editor_language"
    )
    if lang != ss.language:
        ss.language = lang
        ss.editor_code = EDITOR_SAMPLES[lang]
        ss.stdin_input = ""
        ss.exp1 = ss.exp2 = ss.exp3 = None
        ss.run_output = ""
        ss.run_error = ""
        ss.run_ctx = None
        ss.corrected_code = ""
        ss.correction_ctx = None
    if c2.button("📄 New File", key="new_editor_file"):
        ss.editor_code = EDITOR_SAMPLES[lang]
        ss.stdin_input = ""
        ss.exp1 = ss.exp2 = ss.exp3 = None
        ss.run_output = ""
        ss.run_error = ""
        ss.run_ctx = None
        ss.corrected_code = ""
        ss.correction_ctx = None
    run_btn = c3.button(
        "▶ Run Code",
        type="primary",
        key="run_editor_code"
    )
    st.text_area(
        "Code",
        key="editor_code",
        height=300,
        label_visibility="collapsed",
        placeholder="# Write your code here..."
    )
    st.text_area(
        "📥 Program Input (Stdin) — Type values here if your code asks for input",
        key="stdin_input",
        height=100,
        help="If your code uses input(), scanf(), or Scanner, type the number or text here BEFORE clicking Run.",
        placeholder="Enter input (if needed)..."
    )
    ctx = (lang, ss.editor_code)
    if run_btn:
        ss.corrected_code = ""
        ss.correction_ctx = None
        with st.spinner("️ Compiling & running..."):
            out, err = run_code(
                ss.editor_code,
                lang,
                ss.get("stdin_input", "")
            )
            ss.run_output = out or ""
            ss.run_error = err or ""
            ss.run_ctx = ctx
    if ss.get("run_ctx") == ctx:
        if ss.get("run_error"):
            st.markdown("### ❌ Code Error")
            raw_error = ss.get("run_error", "").strip()
            st.code(raw_error, language="text")
            st.markdown("###  AI Code Fix")
            st.info(
                "Your code has an error. Click **Fix My Code** and AI Coding "
                "Mentor will generate corrected code and explain the problem."
            )
            if st.button(
                "🛠️ Fix My Code",
                type="primary",
                key="fix_my_code"
            ):
                with st.spinner("🤖 AI is finding and fixing the error..."):
                    correction_prompt = f"""
                    You are an expert programming mentor.
                    Language: {lang}
                    The student wrote this code:
                    ```{lang}
                    {ss.editor_code}
                    ```
                    The program produced this error:
                    ```text
                    {raw_error}
                    ```
                    Return your answer in exactly these sections:
                    ### What is wrong
                    Explain the syntax/runtime/logic error simply.
                    ### Corrected Code
                    Give the COMPLETE corrected code, not only the changed line.
                    ### Why it works
                    Give a short explanation of the correction.
                    Rules:
                    - Preserve the student's original purpose.
                    - Do not remove required functionality.
                    - Fix syntax errors completely.
                    - Fix obvious runtime errors related to the shown error.
                    - Keep the solution beginner-friendly.
                    - Do not invent missing requirements.
                    """
                    try:
                        correction = editor_ai(
                            "fix",
                            correction_prompt,
                            lang
                        )
                    except Exception as ex:
                        correction = (
                            "### What is wrong\n"
                            f"The program reported: `{raw_error}`\n\n"
                            "### Corrected Code\n"
                            "AI correction could not be generated right now.\n\n"
                            f"### Why it works\n{ex}"
                        )
                    ss.corrected_code = correction or ""
                    ss.correction_ctx = ctx
        if ss.get("corrected_code") and ss.get("correction_ctx") == ctx:
            st.markdown(ss.corrected_code)
            match = re.search(
                r"```(?:python|py|java|c|cpp|c\+\+|javascript|js|typescript|ts|php|ruby|go|rust|kotlin|swift|bash|sh)?\s*\n(.*?)```",
                ss.corrected_code,
                flags=re.IGNORECASE | re.DOTALL
            )
            if match:
                fixed_code = match.group(1).strip()
                st.markdown("### 📝 Corrected Code")
                st.code(
                    fixed_code,
                    language=lang.lower()
                )
                if st.button(
                    "✅ Use Corrected Code",
                    key="use_corrected_code"
                ):
                    ss.editor_code = fixed_code
                    ss.run_output = ""
                    ss.run_error = ""
                    ss.run_ctx = None
                    ss.corrected_code = ""
                    ss.correction_ctx = None
                    st.rerun(scope="fragment")
        else:
            st.markdown("### 💻 Output")
            out = ss.get("run_output", "")
            if out:
                st.code(out, language="text")
            else:
                st.code("(no output)")
            st.success("✅ Code executed successfully.")
    st.divider()
    t1, t2, t3 = st.tabs(
        ["Explain Code", "Line by Line", "Summary"]
    )
    with t1:
        if st.button("Explain", key="e1"):
            with st.spinner("🤖 AI reading code..."):
                ss.exp1 = editor_ai(
                    "explain",
                    ss.editor_code,
                    lang
                )
                ss.exp1_ctx = ctx
        if (
            ss.get("exp1")
            and ss.get("exp1_ctx") == ctx
        ):
            st.markdown(ss.exp1)
    with t2:
        if st.button("Line by Line", key="e2"):
            with st.spinner("🔍 Analyzing..."):
                ss.exp2 = editor_ai(
                    "line",
                    ss.editor_code,
                    lang
                )
                ss.exp2_ctx = ctx
        if (
            ss.get("exp2")
            and ss.get("exp2_ctx") == ctx
        ):
            st.markdown(ss.exp2)
    with t3:
        if st.button("Summary", key="e3"):
            with st.spinner("📝 Summarizing..."):
                ss.exp3 = editor_ai(
                    "summary",
                    ss.editor_code,
                    lang
                )
                ss.exp3_ctx = ctx
        if (
            ss.get("exp3")
            and ss.get("exp3_ctx") == ctx
        ):
            st.markdown(ss.exp3)

def page_mentor():
    st.markdown("### 🤖 AI Mentor <span class='purple' style='font-size:.9rem'>● Online</span>", unsafe_allow_html=True)
    st.caption("Paste code, ask concepts, or share a  screenshot of your code/error — I'll analyse it and reply with fixed code.")
    up = st.file_uploader(
        "📷 Share a screenshot (code or error)",
        type=["png", "jpg", "jpeg"],
        label_visibility="collapsed",
        key="mentor_img",
    )
    if up is not None and ss.get("last_img_name") != up.name:
        ss.last_img_name = up.name
        img_bytes = up.read()
        ss.chat.append(dict(role="user", content=f" Shared a screenshot: {up.name}", image=img_bytes))
        with st.spinner("Reading text from your image (OCR)…"):
            reply = vision_analyze(img_bytes)
            ss.chat.append(dict(role="assistant", content=reply))
        st.rerun()
    if ss.get("last_ocr"):
        with st.expander("📄 Text extracted from your last screenshot"):
            st.code(ss.last_ocr, language="text")
        if st.button(" Send this to the Code Editor"):
            ss.editor_code = ss.last_ocr
            ss.page = "editor"
            st.rerun()
    for m in ss.chat:
        if m["role"] == "user":
            st.markdown(
                f"<div class='msg-row right'><div class='bubble-user'>{fmt_bubble(m['content'])}</div></div>",
                unsafe_allow_html=True,
            )
            if m.get("image"):
                st.image(m["image"], width=480)
        else:
            st.markdown(
                f"<div class='msg-row'><div class='bubble-ai'>🤖 <b>AI Mentor</b><br>{fmt_bubble(m['content'])}</div></div>",
                unsafe_allow_html=True,
            )
    with st.expander("🩺 Quick Error Diagnosis"):
        st.caption("Paste the actual code or traceback here. The diagnosis will use your input, not a demo example.")
        quick_code = st.text_area(
            "Code / traceback",
            value=ss.get("last_ocr", ""),
            height=220,
            key="quick_diagnosis_text",
            placeholder="Paste your Python code or complete traceback here...",
        )
        quick_language = st.selectbox(
            "Language",
            ["Python", "C", "C++", "Java", "JavaScript"],
            index=0,
            key="quick_diagnosis_language",
        )
        if st.button("🔍 Diagnose Actual Code", type="primary", key="err_btn"):
            supplied = (quick_code or "").strip()
            if not supplied:
                st.error("Please paste code or a traceback first.")
            elif quick_language == "Python":
                result = diagnose_python_code(supplied)
                ss.chat.append(dict(role="user", content="🩺 Diagnose my actual code"))
                ss.chat.append(dict(role="assistant", content=result))
                st.rerun()
            else:
                prompt = (
                    f"Diagnose ONLY this {quick_language} code or traceback. Do not invent examples. "
                    "Explain the exact error and provide complete corrected code if possible.\n\n"
                    f"```{quick_language.lower()}\n{supplied}\n```"
                )
                with st.spinner("Diagnosing your actual code..."):
                    result = ai_call("coder", prompt)
                ss.chat.append(dict(role="user", content="🩺 Diagnose my actual code"))
                ss.chat.append(dict(role="assistant", content=result))
                st.rerun()
    if prompt := st.chat_input("Type your message…"):
        ss.chat.append(dict(role="user", content=prompt))
        with st.spinner("Mentor is typing…"):
            reply = ai_call("coder", prompt)
            ss.chat.append(dict(role="assistant", content=reply))
        st.rerun()

def page_agent():
    st.markdown("### 🧠 Agentic AI <span class='purple' style='font-size:.9rem'>● Autonomous</span>", unsafe_allow_html=True)
    st.caption(
        "Give the agent a coding GOAL instead of a single question. It plans the approach, "
        "writes the code, runs it with the real code runner, reads the actual result, and "
        "automatically fixes its own mistakes — looping until the goal is met or attempts run out."
    )

    with st.expander("ℹ️ How this is different from the AI Mentor", expanded=False):
        st.markdown(
            "- **AI Mentor** → you ask one question, it gives one answer.\n"
            "- **Agentic AI** → you give one *goal*. The agent plans, writes, **executes**, "
            "observes the real output/errors, and **self-corrects on its own** across several "
            "attempts before handing back a finished result."
        )

    col1, col2 = st.columns([3, 1])
    with col1:
        goal = st.text_area(
            "🎯 Goal for the agent",
            placeholder="e.g. Write a program that reads a list of numbers and prints the "
                        "second-largest value, and handles duplicate values correctly.",
            height=120,
            key="agent_goal",
        )
    with col2:
        common_agent_languages = ["Python", "C", "C++", "Java", "JavaScript", "Other (generate only)"]
        agent_lang_choice = st.selectbox(
            "Language",
            common_agent_languages,
            index=0,
            key="agent_language_choice",
        )
        if agent_lang_choice == "Other (generate only)":
            agent_lang = st.text_input(
                "Language / framework",
                value=ss.get("agent_custom_language", "TypeScript"),
                key="agent_custom_language",
                placeholder="e.g. Rust, Go, PHP, Kotlin, Swift, SQL, React, HTML/CSS",
            ).strip() or "TypeScript"
        else:
            agent_lang = agent_lang_choice
        max_iters = st.slider("Repair attempts if code fails", 1, 3, min(3, max(1, ss.agent_max_iters)), key="agent_max_iters")

    with st.expander("⌨️ Optional standard input for the program"):
        agent_stdin = st.text_area("stdin", value="", height=80, key="agent_stdin", label_visibility="collapsed")

    run_clicked = st.button("🚀 Run Agent", type="primary", key="agent_run_btn")

    if run_clicked:
        goal_text = (goal or "").strip()
        if not goal_text:
            st.error("Please describe a goal for the agent first.")
        elif ss.mode == "demo":
            st.error(
                "Agentic AI needs a real model. Demo mode uses predefined examples and "
                "cannot reliably generate or self-correct code. Open Settings → AI Model "
                "Settings and select API or Local mode first."
            )
        else:
            try:
                with st.spinner("Agent: generating code, then checking it…"):
                    result = run_coding_agent(
                        goal=goal_text,
                        language=agent_lang,
                        max_iters=max_iters,
                        stdin_text=agent_stdin,
                    )
                ss.agent_last_result = result
                save_agent_run(
                    uid=ss.user["id"],
                    name=ss.user["name"],
                    goal=result["goal"],
                    language=result["language"],
                    iterations=result["iterations"],
                    success=result["success"],
                    final_code=result["final_code"],
                    final_output=result["final_output"],
                )
            except Exception as exc:
                ss.agent_last_result = None
                st.error(f"Agent failed: {type(exc).__name__}: {exc}")
                st.info(
                    "Check Settings → AI Model Settings. For API mode, verify your Hugging "
                    "Face token and that the configured model supports inference. For Local "
                    "mode, ensure the model and required packages fit your computer's resources."
                )

    result = ss.agent_last_result
    if result:
        st.divider()
        status = "✅ Goal reached" if result["success"] else "⚠️ Needs manual review"
        st.markdown(f"#### {status} — {result['iterations']} attempt(s), `{result['language']}`")

        st.markdown("##### 📦 Final Code")
        final_code = _strip_non_code(result["final_code"])
        if not _looks_like_code(final_code, result["language"]):
            final_code = result["final_code"].strip()
        st.code(final_code, language=result["language"].lower())
        st.download_button(
            "⬇️ Download final code",
            data=final_code,
            file_name=f"agent_solution.{ {'Python':'py','C':'c','C++':'cpp','Java':'java','JavaScript':'js'}[result['language']] }",
            key="agent_download",
        )
        if st.button("✉️ Send final code to Code Editor", key="agent_to_editor"):
            ss.editor_code = final_code
            ss.language = result["language"]
            ss.page = "editor"
            st.rerun()

    with st.expander("🕘 My past agent runs"):
        past = get_agent_runs(ss.user["id"], limit=15)
        if not past:
            st.caption("No agent runs yet — set a goal above and click Run Agent.")
        else:
            hist_df = pd.DataFrame([
                {
                    "Date": (r.get("date") or "")[:19].replace("T", " "),
                    "Goal": (r.get("goal") or "")[:60] + ("…" if len(r.get("goal") or "") > 60 else ""),
                    "Language": r.get("language"),
                    "Attempts": r.get("iterations"),
                    "Result": "✅ Success" if r.get("success") else "⚠️ Review needed",
                }
                for r in past
            ])
            bg_dataframe(hist_df, hide_index=True, use_container_width=True)

def page_quiz():
    if ss.quiz and ss.quiz.get("done"):
        qz = ss.quiz
        st.markdown("<div class='center' style='font-size:64px'></div>", unsafe_allow_html=True)
        st.markdown(
            f"<h2 class='center'>Great Job! 🎉</h2>"
            f"<h1 class='center purple'>{qz['score']} / {len(qz['qs'])}</h1>"
            f"<p class='center'><b>{qz['acc']}% Accuracy</b>"
            f"{' — 🎓 Certificate earned!' if qz['acc'] >= MIN_PASS_SCORE else ''}</p>",
            unsafe_allow_html=True,
        )
        if qz.get("unit_idx") is not None:
            if qz["acc"] >= MIN_PASS_SCORE:
                st.success("✅ Unit completed — the next unit is now unlocked!")
            else:
                st.warning(
                    f"️ You need ≥ {MIN_PASS_SCORE}% to unlock the next unit. "
                    "Review the lesson and try again!"
                )
        c1, c2 = st.columns(2)
        if c1.button("🔍 Review Answers", type="primary"):
            for i, (x, a) in enumerate(zip(qz["qs"], qz["answers"]), 1):
                with st.expander(f"Q{i}: {x['q']}"):
                    user_ans = x["o"][a] if a is not None else "—"
                    st.write(f"Your answer: **{user_ans}**")
                    st.write(f"Correct: **{x['o'][x['a']]}**")
        back = qz.get("back", "dashboard")
        if c2.button(
            "← Back to " + ("Learning Path" if back == "learn" else "Dashboard")
        ):
            ss.quiz = None
            ss.page = back
            st.rerun()
        return
    if not ss.quiz:
        st.markdown(f"### ❓ {ss.language} Quiz")
        with st.form("qsetup"):
            topic = st.text_input("Topic", value=ss.language)
            c1, c2 = st.columns(2)
            with c1:
                difficulty = st.selectbox(
                    "Difficulty",
                    ["Easy", "Medium", "Advance"],
                    index=1,
                    key="diff_sel",
                )
            with c2:
                n = st.selectbox(
                    "Total Questions",
                    [5, 10, 15, 20],
                    index=3,
                    key="num_q",
                )
            if st.form_submit_button("Start Quiz", type="primary"):
                requested_n = int(n)
                clean_topic = str(topic or "").strip() or ss.language

                # Start immediately from the built-in question bank. Do not make
                # one slow network/model request per question when the user clicks.
                bank = difficulty_bank(ss.language, difficulty)
                random.shuffle(bank)

                # Remove duplicate/invalid entries before selecting questions.
                qs = []
                seen = set()
                for item in bank:
                    try:
                        question = str(item["q"]).strip()
                        options = list(item["o"])
                        answer = int(item["a"])
                        if (not question or question in seen or len(options) < 4
                                or answer < 0 or answer >= 4):
                            continue
                        qs.append({"q": question, "o": options[:4], "a": answer})
                        seen.add(question)
                        if len(qs) >= requested_n:
                            break
                    except (KeyError, TypeError, ValueError, IndexError):
                        continue

                if len(qs) < requested_n:
                    st.error(
                        f"Only {len(qs)} valid {difficulty.lower()} questions are available "
                        f"for {ss.language}. Please choose {len(qs)} or fewer questions."
                    )
                    return

                ss.quiz = dict(
                    qs=qs,
                    i=0,
                    answers=[None] * requested_n,
                    topic=f"{clean_topic} ({difficulty})",
                    difficulty=difficulty,
                    requested_count=requested_n,
                    back="dashboard",
                )
                st.rerun()
        return
    qz = ss.quiz
    total = len(qz["qs"])
    current = qz["i"]
    qq = qz["qs"][current]
    st.markdown(
        f"### {qz['topic']} — Question {current + 1} of {total}"
    )
    st.progress((current + 1) / total)
    st.markdown(f"**{qq['q']}**")
    sel = st.radio(
        "Answer",
        qq["o"],
        index=(
            qz["answers"][current]
            if qz["answers"][current] is not None
            else None
        ),
        key=f"opt_{id(qz)}_{current}",
    )
    if sel is not None:
        qz["answers"][current] = qq["o"].index(sel)
    c1, c2 = st.columns(2)
    if c1.button(
        "← Previous",
        disabled=(current == 0),
        key=f"prev_{id(qz)}_{current}",
    ):
        if current > 0:
            qz["i"] -= 1
            st.rerun()
    next_label = "Next →" if current < total - 1 else "✅ Submit"
    if c2.button(
        next_label,
        type="primary",
        key=f"next_{id(qz)}_{current}",
    ):
        if current < total - 1:
            qz["i"] += 1
            st.rerun()
        else:
            correct = sum(
                1
                for x, a in zip(qz["qs"], qz["answers"])
                if a == x["a"]
            )
            acc = round(100 * correct / total)
            now = datetime.now().isoformat()
            q(
                "INSERT INTO quiz_results("
                "user_id,user_name,title,score,total,accuracy,xp,date"
                ") VALUES(?,?,?,?,?,?,?,?)",
                (
                    ss.user["id"],
                    ss.user["name"],
                    qz["topic"],
                    correct,
                    total,
                    acc,
                    correct * 10,
                    now,
                ),
            )
            if acc >= MIN_PASS_SCORE:
                if qz.get("unit_idx") is not None:
                    cert_type = "unit"
                    cert_difficulty = "Unit"
                    cert_course = qz["topic"]
                    cert_unit_idx = qz.get("unit_idx")
                    cert_language = qz.get("unit_lang", ss.language)
                else:
                    cert_type = "quiz"
                    cert_difficulty = qz.get("difficulty", "Medium")
                    cert_course = f"{ss.language} {cert_difficulty} Quiz"
                    cert_unit_idx = None
                    cert_language = ss.language
                q(
                    "INSERT INTO certificates("
                    "user_id,user_name,course,accuracy,date,cert_type,"
                    "difficulty,unit_idx,language"
                    ") VALUES(?,?,?,?,?,?,?,?,?)",
                    (
                        ss.user["id"],
                        ss.user["name"],
                        cert_course,
                        acc,
                        now[:10],
                        cert_type,
                        cert_difficulty,
                        cert_unit_idx,
                        cert_language,
                    ),
                )
                if qz.get("unit_idx") is not None and acc >= MIN_PASS_SCORE:
                    q(
                        "DELETE FROM unit_progress "
                        "WHERE user_id=? AND language=? AND unit_idx=?",
                        (
                            ss.user["id"],
                            qz.get("unit_lang", ss.language),
                            qz["unit_idx"],
                        ),
                    )
                    q(
                        "INSERT INTO unit_progress("
                        "user_id,language,unit_idx,accuracy,date"
                        ") VALUES(?,?,?,?,?)",
                        (
                            ss.user["id"],
                            qz.get("unit_lang", ss.language),
                            qz["unit_idx"],
                            acc,
                            now[:10],
                        ),
                    )
            qz["score"], qz["acc"], qz["done"] = correct, acc, True
            st.rerun()

def page_history():
    st.markdown("### 🕘 Quiz History")
    rows = q("SELECT * FROM quiz_results WHERE user_id=? ORDER BY id DESC", (ss.user["id"],), True)
    if not rows:
        st.info("📭 No attempts yet — take your first quiz! ❓")
        return
    bg_dataframe(
        pd.DataFrame(rows)[["title", "score", "total", "accuracy", "xp", "date"]],
        hide_index=True, use_container_width=True,
    )

def page_progress():
    st.markdown("### 📊 Progress & Certificates")
    s = user_stats(ss.user["id"])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Quizzes", s["quizzes"])
    c2.metric("Accuracy", f"{s['accuracy']}%")
    c3.metric("XP Earned", s["xp"])
    c4.metric("Streak", s["streak"])
    st.markdown("**Accuracy Over Time**")
    bg_area_chart(s["history"] or [0])
    st.markdown("**Top Skills**")
    for lang, a in (s["skills"] or {ss.language: 0}).items():
        st.write(f"{LANGS.get(lang, ('💻', ''))[0]} {lang}")
        st.progress(int(a) / 100)
        st.caption(f"{a:.0f}%")
    st.markdown("**Learning Path Progress**")
    for lg in LANGS:
        dm = unit_done_map(ss.user["id"], lg)
        tot = len(CURRICULUM.get(lg, []))
        if tot:
            st.write(f"{lg}: {len(dm)}/{tot} units")
    st.divider()
    st.markdown(f"#### 🎓 My Certificates (score ≥ {MIN_PASS_SCORE}%)")
    certs = q(
        "SELECT * FROM certificates WHERE user_id=? ORDER BY id DESC",
        (ss.user["id"],),
        True,
    ) or []
    unit_certs = [c for c in certs if str(c.get("cert_type") or "unit").lower() != "quiz"]
    quiz_certs = [c for c in certs if str(c.get("cert_type") or "").lower() == "quiz"]
    if not certs:
        st.caption(
            f"Complete a unit quiz or a main quiz with {MIN_PASS_SCORE}%+ "
            "to earn the corresponding certificate."
        )
    if unit_certs:
        st.markdown("##### 🎓 Unit Certificates")
        for c in unit_certs:
            c1, c2 = st.columns([4, 1])
            c1.markdown(
                f"**🎓 {c['course']}** — {c['accuracy']:.0f}% · 📅 {c['date']}"
            )
            c2.download_button(
                " Download",
                cert_html(c),
                file_name=(
                    f"Unit_Certificate_{c['id']:05d}.html"
                ),
                key=f"dl_unit_{c['id']}",
            )
    if quiz_certs:
        st.markdown("##### 🏆 Professional Quiz Certificates")
        for c in quiz_certs:
            level = c.get("difficulty") or "Quiz"
            language = c.get("language") or ss.language
            c1, c2 = st.columns([4, 1])
            c1.markdown(
                f"**🏆 {language} {level} Quiz** — "
                f"{c['accuracy']:.0f}% · 📅 {c['date']}  "
                f"· `ACM-Q-{int(c['id']):06d}`"
            )
            c2.download_button(
                "📥 Download",
                cert_html(c),
                file_name=(
                    f"Quiz_Certificate_{language}_{level}_{c['id']:05d}.html"
                ).replace(" ", "_"),
                key=f"dl_quiz_{c['id']}",
            )

def page_resources():
    st.markdown("### 📚 Learning Resources")
    rows = q("SELECT * FROM resources ORDER BY category, title", fetch=True) or []
    for cat in sorted({r["category"] for r in rows}):
        with st.expander(f"📂 {cat}", expanded=(cat == ss.language)):
            for r in [x for x in rows if x["category"] == cat]:
                st.markdown(f"• [{r['title']}]({r['url']})")

def page_settings():
    st.markdown("### ️ Settings")
    st.markdown(
        f"""<div class='profile-head'><div style='font-size:44px'>👤</div>
        <div><b style='font-size:1.15rem'>{ss.user['name']}</b><br>
        🎓 Student ·  {ss.user.get('email', 'N/A')}</div></div>""",
        unsafe_allow_html=True,
    )
    new_name = st.text_input("Display name", value=ss.user["name"])
    lang = st.selectbox("Preferred language", list(LANGS), index=list(LANGS).index(ss.language))
    if st.button("💾 Save Profile"):
        q("UPDATE users SET name=?, language=? WHERE id=?", (new_name, lang, ss.user["id"]))
        ss.user["name"] = new_name
        ss.language = lang
        st.success("✅ Saved!")
        st.rerun()
    st.divider()
    st.markdown("####  AI Model Settings")
    ss.mode = st.selectbox("Mode", ["demo", "api", "local"], index=["demo", "api", "local"].index(ss.mode))
    if ss.mode == "local":
        st.caption("Local mode uses Ollama on your laptop. No Hugging Face model download is required.")
        ss.ollama_url = st.text_input(
            "Ollama URL", value=ss.get("ollama_url", OLLAMA_URL),
            help="Usually http://127.0.0.1:11434"
        ).strip().rstrip("/") or OLLAMA_URL
        ss.ollama_model = st.text_input(
            "Ollama model name", value=ss.get("ollama_model", OLLAMA_MODEL_DEFAULT),
            help="Must match a model shown by `ollama list`, e.g. qwen2.5-coder:7b"
        ).strip() or OLLAMA_MODEL_DEFAULT
        if st.button("🔌 Test Ollama connection", key="test_ollama_connection"):
            try:
                req = urllib.request.Request(ss.ollama_url + "/api/tags", method="GET")
                with urllib.request.urlopen(req, timeout=8) as response:
                    model_data = json.loads(response.read().decode("utf-8"))
                installed = [m.get("name", "") for m in model_data.get("models", [])]
                st.success("Connected to Ollama.")
                st.write("Installed models:", ", ".join(installed) if installed else "No models found")
                if ss.ollama_model not in installed and not any(
                    name.split(":")[0] == ss.ollama_model.split(":")[0] for name in installed
                ):
                    st.warning(f"`{ss.ollama_model}` was not found in the installed model list. Run `ollama pull {ss.ollama_model}` or select an installed model.")
            except Exception as exc:
                st.error(f"Could not reach Ollama: {exc}. Start Ollama and confirm the URL.")
    elif ss.mode == "api":
        ss.hf_token = st.text_input("HF Token (optional)", type="password", value=ss.hf_token)
        st.caption(f"General: `{GENERAL_MODEL}` · Coder: `{CODER_MODEL}` · Vision: `{VISION_MODEL}`")
    st.divider()
    if st.button("🚪 Logout", type="primary"):
        ss.user = None
        ss.is_admin = False
        ss.chat = []
        ss.quiz = None
        ss.page = "splash"
        st.rerun()

# ----------------------------- ADMIN PAGES -----------------------------
def page_a_dashboard():
    st.markdown("## 🧑🏻‍💼Admin Dashboard")
    users_rows = q("SELECT * FROM users", fetch=True) or []
    quizzes = q("SELECT * FROM quiz_results", fetch=True) or []
    certs = q("SELECT * FROM certificates", fetch=True) or []
    units = q("SELECT * FROM unit_progress", fetch=True) or []
    acc = round(sum(x["accuracy"] for x in quizzes) / len(quizzes)) if quizzes else 0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Users", len(users_rows))
    c2.metric("Quiz Attempts", len(quizzes))
    c3.metric("Certificates Issued", len(certs))
    unit_count = sum(1 for c in certs if str(c.get("cert_type") or "unit").lower() != "quiz")
    quiz_count = sum(1 for c in certs if str(c.get("cert_type") or "").lower() == "quiz")
    st.caption(f"🎓 Unit: {unit_count}  ·  🏆 Quiz: {quiz_count}")
    c4.metric("Avg Accuracy", f"{acc}%")
    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Total XP Awarded", sum(x["xp"] for x in quizzes))
    c6.metric("Units Completed", len(units))
    c7.metric("Pass Rate (≥70%)",
    f"{round(100 * sum(1 for x in quizzes if x['accuracy'] >= MIN_PASS_SCORE) / len(quizzes)) if quizzes else 0}%")
    c8.metric("Active Days", len({x['date'][:10] for x in quizzes}) if quizzes else 0)
    st.markdown("### 📈 Interactive Analytics")
    def click_bar(key: str, df: pd.DataFrame, cat: str) -> List[str]:
        bg_bar_chart(
            df,
            x=cat,
            y="value",
            key=key,
            height=CHART_HEIGHT,
        )
        options = ["—"] + df[cat].astype(str).tolist()
        ch = st.selectbox(
            f"Pick a {cat}",
            options,
            key=key + "_select",
        )
        return [] if ch == "—" else [ch]
    def detail_box(rows: List[Dict], cols: List[str], caption: str):
        if not rows:
            st.info("No records.")
            return
        st.caption(caption)
        bg_dataframe(pd.DataFrame(rows)[cols], hide_index=True, use_container_width=True)
    r1, r2 = st.columns(2)
    with r1:
        st.markdown("#### 📅 Quiz Attempts per Day")
        if quizzes:
            df = pd.DataFrame(quizzes)
            df["day"] = df["date"].str[:10]
            g = df.groupby("day").size().reset_index(name="value").sort_values("day")
            sel = click_bar("ch_day", g, "day")
            if sel:
                d = sel[0]
                recs = [x for x in quizzes if x["date"][:10] == d]
                m1, m2, m3 = st.columns(3)
                m1.metric("Attempts", len(recs))
                m2.metric("Unique Students", len({x['user_id'] for x in recs}))
                m3.metric("Avg Accuracy", f"{round(sum(x['accuracy'] for x in recs) / len(recs))}%")
                detail_box(recs, ["user_name", "title", "score", "total", "accuracy", "xp"], f"📅 All attempts on {d}")
        else:
            st.info("No quiz attempts yet.")
    with r2:
        st.markdown("#### 🌐 Users per Language")
        if users_rows:
            g = pd.DataFrame(users_rows).groupby("language").size().reset_index(name="value")
            sel = click_bar("ch_lang", g, "language")
            if sel:
                L = sel[0]
                us = [u for u in users_rows if u["language"] == L]
                lq = [x for x in quizzes if str(x.get("title", "")).startswith(L)]
                m1, m2, m3 = st.columns(3)
                m1.metric("Users", len(us))
                m2.metric(f"{L} Attempts", len(lq))
                m3.metric("Avg Accuracy", f"{round(sum(x['accuracy'] for x in lq) / len(lq)) if lq else 0}%")
                detail_box(us, ["name", "email", "created_at"], f"🌐 {L} students")
        else:
            st.info("No users yet.")
    r3, r4 = st.columns(2)
    with r3:
        st.markdown("#### 🎯 Avg Accuracy per Topic")
        if quizzes:
            g = pd.DataFrame(quizzes).groupby("title")["accuracy"].mean().round(0).reset_index(name="value")
            sel = click_bar("ch_topic", g, "title")
            if sel:
                T = sel[0]
                recs = sorted([x for x in quizzes if x["title"] == T], key=lambda x: x["accuracy"], reverse=True)
                m1, m2, m3 = st.columns(3)
                m1.metric("Attempts", len(recs))
                m2.metric("Best Score", f"{recs[0]['score']}/{recs[0]['total']}")
                m3.metric("Top Student", recs[0]["user_name"])
                detail_box(recs, ["user_name", "score", "total", "accuracy", "xp", "date"], f"🎯 {T} — ranked")
        else:
            st.info("No data yet.")
    with r4:
        st.markdown("#### 📉 Accuracy Distribution")
        if quizzes:
            labels = [f"{b}-{b+9}" for b in range(0, 100, 10)]
            vals = [0] * 10
            for x in quizzes:
                vals[min(int(x["accuracy"] // 10), 9)] += 1
            g = pd.DataFrame({"range": labels, "value": vals})
            sel = click_bar("ch_dist", g, "range")
            if sel:
                lab = sel[0]
                lo = int(lab.split("-")[0])
                hi = 100 if lo == 90 else lo + 9
                recs = [x for x in quizzes if lo <= x["accuracy"] <= hi]
                st.metric(f"Attempts scored {lab}%", len(recs))
                detail_box(recs, ["user_name", "title", "accuracy", "date"], f" Attempts with accuracy {lab}%")
        else:
            st.info("No data yet.")
    r5, r6 = st.columns(2)
    with r5:
        st.markdown("####  Certificates per Course")
        if certs:
            g = pd.DataFrame(certs).groupby("course").size().reset_index(name="value").sort_values("value", ascending=False)
            sel = click_bar("ch_cert", g, "course")
            if sel:
                C = sel[0]
                recs = [c for c in certs if c["course"] == C]
                st.metric("Certificates issued", len(recs))
                detail_box(recs, ["user_name", "accuracy", "date"], f"🏆 {C} — certified students")
        else:
            st.info("No certificates yet.")
    with r6:
        st.markdown("#### 🎓 Unit Completions per Language")
        if units:
            g = pd.DataFrame(units).groupby("language").size().reset_index(name="value")
            sel = click_bar("ch_unit", g, "language")
            if sel:
                L = sel[0]
                recs = [u for u in units if u["language"] == L]
                uname = {u["id"]: u["name"] for u in users_rows}
                st.metric("Units completed", len(recs))
                detail_box(
                    [{**r, "user_name": uname.get(r["user_id"], str(r["user_id"]))} for r in recs],
                    ["user_name", "unit_idx", "accuracy", "date"],
                    f"🎓 {L} learning-path progress",
                )
        else:
            st.info("No learning-path progress yet.")

def page_a_users():
    st.markdown("## 👥 User Management (CRUD)")
    st.markdown("### 📊 User Activity & Analytics")
    all_users = q("SELECT * FROM users", fetch=True) or []
    if all_users:
        df_users = pd.DataFrame(all_users)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Accounts", len(df_users))
        m2.metric("Students", len(df_users[df_users['role'] == 'student']))
        m3.metric("Admins", len(df_users[df_users['role'] == 'admin']))
        m4.metric("Languages", df_users['language'].nunique())
        st.divider()
        st.markdown("#### 📈 Account Creation Trend")
        try:
            df_users['created_date'] = pd.to_datetime(df_users['created_at'], errors='coerce').dt.date
            df_users = df_users.dropna(subset=['created_date'])
            if len(df_users) > 0:
                reg_counts = df_users.groupby('created_date').size().reset_index(name='Registrations')
                bg_line_chart(
                    reg_counts.set_index('created_date'),
                    use_container_width=True,
                    height=320,
                    key="user_reg_trend"
                )
            else:
                st.info("No valid registration dates found.")
        except Exception as e:
            st.warning(f"Could not parse registration dates: {e}")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("####  Preferred Languages")
            lang_counts = df_users['language'].value_counts().reset_index()
            lang_counts.columns = ['Language', 'Count']
            bg_bar_chart(
                lang_counts.set_index('Language'),
                use_container_width=True,
                height=320,
                key="user_lang_dist"
            )
        with c2:
            st.markdown("#### 🛡️ Role Distribution")
            role_counts = df_users['role'].value_counts().reset_index()
            role_counts.columns = ['Role', 'Count']
            bg_bar_chart(
                role_counts.set_index('Role'),
                use_container_width=True,
                height=320,
                key="user_role_dist"
            )
    else:
        st.info("📭 No users found. Add your first user below!")
    st.divider()
    st.caption("Add, edit, or permanently delete user accounts.")
    edit_id = ss.get("edit_user_id")
    with st.form("user_form", clear_on_submit=False):
        st.markdown("### ️ Add / Edit User")
        if edit_id:
            row = q("SELECT * FROM users WHERE id=?", (edit_id,), True)
            if row:
                row = row[0]
                n_val, e_val, p_val, r_val, l_val = row["name"], row["email"], "", row["role"], row["language"]
            else:
                edit_id = None
                ss.edit_user_id = None
                n_val, e_val, p_val, r_val, l_val = "", "", "", "student", "Python"
        else:
            n_val, e_val, p_val, r_val, l_val = "", "", "", "student", "Python"
        c1, c2 = st.columns(2)
        name = c1.text_input("Full Name", value=n_val)
        email = c2.text_input("Email (Unique)", value=e_val)
        c3, c4, c5 = st.columns(3)
        password = c3.text_input("Password" + (" (Leave blank to keep current)" if edit_id else ""), type="password", value=p_val)
        role = c4.selectbox("Role", ["student", "admin"], index=0 if r_val == "student" else 1)
        langs_list = list(LANGS.keys())
        lang_idx = langs_list.index(l_val) if l_val in langs_list else 0
        language = c5.selectbox("Preferred Language", langs_list, index=lang_idx)
        col1, col2 = st.columns(2)
        submit = col1.form_submit_button("💾 Save User", type="primary", use_container_width=True)
        if edit_id:
            cancel = col2.form_submit_button("❌ Cancel Edit", use_container_width=True)
        else:
            cancel = False
        if submit:
            if not name or not email:
                st.error("⚠️ Name and Email are required.")
            elif not edit_id and not password:
                st.error("⚠️ Password is required for new users.")
            else:
                try:
                    if edit_id:
                        if password:
                            q("UPDATE users SET name=?, email=?, password=?, role=?, language=? WHERE id=?",
                            (name, email, password, role, language, edit_id))
                        else:
                            q("UPDATE users SET name=?, email=?, role=?, language=? WHERE id=?",
                            (name, email, role, language, edit_id))
                        st.success("✅ User updated successfully!")
                        ss.edit_user_id = None
                    else:
                        q("INSERT INTO users(name, email, password, role, language, created_at) VALUES(?,?,?,?,?,?)",
                        (name, email, password, role, language, datetime.now().isoformat()))
                        st.success("✅ User created successfully!")
                except sqlite3.IntegrityError:
                    st.error("⚠️ Email already exists. Please use a unique email.")
            st.rerun()
        if cancel:
            ss.edit_user_id = None
            st.rerun()
    st.divider()
    st.markdown("### 📋 Existing Users")
    search = st.text_input("🔍 Search by name or email")
    rows = q("SELECT * FROM users ORDER BY id DESC", fetch=True) or []
    if search:
        rows = [r for r in rows if search.lower() in r["name"].lower() or search.lower() in r["email"].lower()]
    if not rows:
        st.info(" No users found.")
    else:
        df = pd.DataFrame(rows)
        df["id"] = pd.to_numeric(df["id"], errors="coerce")
        min_id = int(df["id"].min())
        max_id = int(df["id"].max())
        st.markdown("#### 🎚️ Filter by User ID")
        id_range = st.slider(
            "Select ID Range",
            min_value=min_id,
            max_value=max_id,
            value=(min_id, max_id)
        )
        filtered_df = df[(df["id"] >= id_range[0]) & (df["id"] <= id_range[1])]
        st.markdown("##### 📊 User Data Overview")
        bg_dataframe(
            filtered_df[["id", "name", "email", "role", "language", "created_at"]],
            hide_index=True,
            use_container_width=True,
            height=300
        )

def page_a_quiz():
    st.markdown("## 📝 Quiz History (All Users)")
    search = st.text_input("🔍 Filter by user or topic")
    rows = q("SELECT user_name,title,score,total,accuracy,xp,date FROM quiz_results ORDER BY id DESC", fetch=True) or []
    if search:
        rows = [r for r in rows if search.lower() in r["user_name"].lower() or search.lower() in r["title"].lower()]
    bg_dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

def page_a_certs():
    st.markdown("## 🏆 User Scores & Certification")
    min_acc = st.slider("Minimum accuracy", 0, 100, 0)
    scores = [r for r in (q("SELECT user_name,title,accuracy,xp,date FROM quiz_results ORDER BY accuracy DESC", fetch=True) or [])
    if r["accuracy"] >= min_acc]
    st.markdown("#### Scores")
    bg_dataframe(pd.DataFrame(scores), hide_index=True, use_container_width=True)
    certs = [c for c in (q("SELECT * FROM certificates ORDER BY id DESC", fetch=True) or [])
    if c["accuracy"] >= min_acc]
    st.markdown("#### Certifications")
    bg_dataframe(
        pd.DataFrame(certs)[["user_name", "course", "accuracy", "date"]] if certs else pd.DataFrame(),
        hide_index=True, use_container_width=True,
    )

def page_a_resources():
    st.markdown("## 📚 Resources Manager")
    with st.form("addres"):
        c1, c2, c3 = st.columns([2, 2, 1])
        t = c1.text_input("Title")
        u = c2.text_input("URL")
        cat = c3.text_input("Category", value="General")
        if st.form_submit_button(" Add Resource", type="primary") and t and u:
            q("INSERT INTO resources(title,url,category,added_by) VALUES(?,?,?,?)", (t, u, cat, "AIOT"))
            st.rerun()
    for r in (q("SELECT * FROM resources ORDER BY id DESC", fetch=True) or []):
        c1, c2 = st.columns([6, 1])
        c1.markdown(f"**{r['title']}** — [{r['url']}]({r['url']})  ·  `{r['category']}`")
        if c2.button("🗑️", key=f"del_{r['id']}"):
            q("DELETE FROM resources WHERE id=?", (r["id"],))
            st.rerun()

def page_a_announcements():
    st.markdown("## 📢 Manage Announcements")
    edit_id = ss.get("edit_announcement_id")
    with st.form("announcement_form", clear_on_submit=False):
        st.markdown("### ✍️ Add / Edit Announcement")
        if edit_id:
            row = q("SELECT * FROM announcements WHERE id=?", (edit_id,), True)
            if row:
                row = row[0]
                t_val, m_val, l_val = row["title"], row["message"], row["target_lang"]
            else:
                edit_id = None
                ss.edit_announcement_id = None
                t_val, m_val, l_val = "", "", "General"
        else:
            t_val, m_val, l_val = "", "", "General"
        c1, c2 = st.columns([2, 1])
        title = c1.text_input("Title", value=t_val)
        langs_list = ["General"] + list(LANGS.keys())
        lang_idx = langs_list.index(l_val) if l_val in langs_list else 0
        lang = c2.selectbox("Target Language", langs_list, index=lang_idx)
        message = st.text_area("Message / Details", value=m_val, height=150)
        col1, col2 = st.columns(2)
        submit = col1.form_submit_button("💾 Save", type="primary", use_container_width=True)
        if edit_id:
            cancel = col2.form_submit_button(" Cancel Edit", use_container_width=True)
        else:
            cancel = False
        if submit:
            if not title or not message:
                st.error("⚠️ Title and Message are required.")
            else:
                if edit_id:
                    q("UPDATE announcements SET title=?, message=?, target_lang=? WHERE id=?",
                    (title, message, lang, edit_id))
                    st.success("✅ Announcement updated successfully!")
                    ss.edit_announcement_id = None
                else:
                    q("INSERT INTO announcements(title, message, target_lang, created_at) VALUES(?,?,?,?)",
                    (title, message, lang, datetime.now().isoformat()))
                    st.success("✅ Announcement created successfully!")
            st.rerun()
        if cancel:
            ss.edit_announcement_id = None
            st.rerun()
    st.divider()
    st.markdown("### 📋 Existing Announcements")
    rows = q("SELECT * FROM announcements ORDER BY id DESC", fetch=True) or []
    if not rows:
        st.info("📭 No announcements found. Create one above!")
    else:
        for r in rows:
            with st.container():
                c1, c2, c3 = st.columns([0.7, 0.15, 0.15])
                c1.markdown(f"**{r['title']}** *({r['target_lang']})*\n{r['message']}\n*📅 {r['created_at'][:10]}*")
                if c2.button("✏️ Edit", key=f"edit_ann_{r['id']}", use_container_width=True):
                    ss.edit_announcement_id = r['id']
                    st.rerun()
                if c3.button("🗑️ Delete", key=f"del_ann_{r['id']}", use_container_width=True):
                    q("DELETE FROM announcements WHERE id=?", (r['id'],))
                    st.rerun()


def page_a_about():
    # ------------------------------------------------------------------
    # ABOUT PAGE — MATCHES THE EXISTING APP UI
    # Uses the same visual language as the rest of the application:
    # purple theme, rounded cards, compact sections and Streamlit tables.
    # Project functionality outside this page is untouched.
    # ------------------------------------------------------------------
    st.markdown("""
    <style>
    .about-wrap { margin-top: -8px; }
    .about-hero {
        padding: 24px 28px;
        border-radius: 18px;
        background: linear-gradient(135deg, #6d28d9 0%, #7c3aed 55%, #9333ea 100%);
        color: white;
        margin-bottom: 18px;
        box-shadow: 0 8px 22px rgba(76, 29, 149, .18);
    }
    .about-hero h1 { margin: 0; font-size: 2rem; }
    .about-hero p { margin: 6px 0 0; opacity: .94; }
    .about-section {
        border-radius: 16px;
        padding: 16px 18px;
        margin: 10px 0 14px;
        border: 1px solid rgba(124,58,237,.14);
        background: rgba(255,255,255,.60);
    }
    .about-card {
        border-radius: 14px;
        padding: 15px;
        min-height: 118px;
        border: 1px solid rgba(124,58,237,.14);
        background: rgba(124,58,237,.055);
        margin-bottom: 12px;
    }
    .about-card h3 { margin: 0 0 7px; font-size: 1.03rem; }
    .about-card p { margin: 0; line-height: 1.42; }
    .about-kpi {
        text-align: center;
        border-radius: 14px;
        padding: 14px 8px;
        border: 1px solid rgba(124,58,237,.16);
        background: rgba(124,58,237,.06);
    }
    .about-kpi .num { font-size: 1.55rem; font-weight: 800; }
    .about-kpi .label { font-weight: 700; font-size: .88rem; }
    .about-kpi .sub { font-size: .76rem; opacity: .72; margin-top: 3px; }
    .about-flow {
        text-align: center;
        border-radius: 12px;
        padding: 12px 5px;
        min-height: 82px;
        background: rgba(124,58,237,.055);
        border: 1px solid rgba(124,58,237,.13);
    }
    .about-flow .icon { font-size: 1.55rem; }
    .about-flow b { display: block; margin-top: 4px; font-size: .86rem; }
    .about-arrow { text-align: center; padding-top: 22px; font-size: 1.25rem; font-weight: 800; }
    .about-highlight {
        padding: 13px 16px;
        border-radius: 12px;
        background: rgba(124,58,237,.07);
        border-left: 5px solid #7c3aed;
        line-height: 1.45;
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown('<div class="about-wrap">', unsafe_allow_html=True)

    st.markdown("""
    <div class="about-hero">
        <h1>ℹ️ About AI Coding Mentor</h1>
        <p>Learn • Practice • Ask AI • Test • Track</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### 📌 Project Overview")
    st.markdown("""
    <div class="about-highlight">
        <b>AI Coding Mentor</b> is a programming-learning platform where students can
        learn concepts, practice code, ask an AI mentor for help, hand off whole coding
        goals to an <b>autonomous Agentic AI</b> that writes, runs and self-fixes its own code,
        solve quizzes, and track their progress from one application.
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### ⚡ Quick View")
    cols = st.columns(6)
    items = [
        ("5", "Languages", "Python • C • C++ • Java • JS"),
        ("AI", "Mentor", "Explain • Generate • Debug"),
        ("🧠", "Agentic AI", "Plan • Code • Run • Self-fix"),
        ("OCR", "Screenshot Help", "Code / Error → Text"),
        ("70%", "Pass Rule", "Next unit unlock"),
        ("SQLite", "Database", "Users • Results • Progress"),
    ]
    for col, (num, label, sub) in zip(cols, items):
        with col:
            st.markdown(
                f'<div class="about-kpi"><div class="num">{num}</div>'
                f'<div class="label">{label}</div><div class="sub">{sub}</div></div>',
                unsafe_allow_html=True
            )

    st.markdown("### 🎯 Main Purpose")
    purpose = st.columns(3)
    cards = [
        ("📚 Learn", "Structured lessons, videos, examples and unit quizzes."),
        ("💻 Practice", "Write and execute programs in supported languages."),
        ("🤖 Improve", "Use AI, OCR, assessment and progress tracking to improve coding."),
    ]
    for col, (title, desc) in zip(purpose, cards):
        with col:
            st.markdown(
                f'<div class="about-card"><h3>{title}</h3><p>{desc}</p></div>',
                unsafe_allow_html=True
            )

    st.markdown("### 🧩 Main Modules")
    modules = [
        ("🎓", "Learning Path", "Lessons + videos + examples + quizzes"),
        ("💻", "Code Editor", "Write and execute code"),
        ("🤖", "AI Mentor", "Explain + generate + debug"),
        ("🧠", "Agentic AI", "Autonomous plan → code → run → self-fix loop"),
        ("📷", "OCR", "Read code/error screenshots"),
        ("❓", "Quiz System", "Easy + Medium + Advance"),
        ("📊", "Progress", "Accuracy + XP + streak + history"),
        ("🏆", "Certification", "Certification records and results"),
        ("🛡️", "Admin Panel", "Users + resources + announcements"),
    ]
    for start in range(0, len(modules), 4):
        row = st.columns(4)
        for col, (icon, title, desc) in zip(row, modules[start:start+4]):
            with col:
                st.markdown(
                    f'<div class="about-card"><h3>{icon} {title}</h3><p>{desc}</p></div>',
                    unsafe_allow_html=True
                )

    st.markdown("### 🔄 Student Learning Flow")
    flow = [
        ("👨‍🎓", "Student"), ("🌐", "Language"), ("📚", "Learn"),

        ("💻", "Code"), ("🤖", "AI Mentor"), ("❓", "Quiz"),

        ("📊", "Progress"), ("🏆", "Certificate")
    ]
    for start in range(0, len(flow), 4):
        row = st.columns(8)
        part = flow[start:start+4]
        for i, (icon, title) in enumerate(part):
            with row[i * 2]:
                st.markdown(
                    f'<div class="about-flow"><div class="icon">{icon}</div><b>{title}</b></div>',
                    unsafe_allow_html=True
                )
            if i < len(part) - 1:
                with row[i * 2 + 1]:
                    st.markdown('<div class="about-arrow">→</div>', unsafe_allow_html=True)

    st.markdown("### 🧠 Agentic AI — Autonomous Coding Agent")
    st.markdown("""
    <div class="about-highlight">
        Unlike the <b>AI Mentor</b>, which answers one question at a time, the
        <b>Agentic AI</b> module is given a single <b>goal</b> and works towards it on its own:
        it plans an approach, writes real code, <b>executes it</b> with the app's own code
        runner, reads the actual output or error, and automatically rewrites the code to fix
        itself — repeating the loop for several attempts until the goal is met.
    </div>
    """, unsafe_allow_html=True)

    st.markdown("#### 🔄 Agent Loop")
    agent_flow = [("🎯", "Goal"), ("🧭", "Plan"), ("✍️", "Code"), ("▶️", "Run"), ("🛠️", "Self-Fix"), ("✅", "Deliver")]
    row = st.columns(11)
    slot = 0
    for i, (icon, title) in enumerate(agent_flow):
        with row[slot]:
            st.markdown(
                f'<div class="about-flow"><div class="icon">{icon}</div><b>{title}</b></div>',
                unsafe_allow_html=True
            )
        slot += 1
        if i < len(agent_flow) - 1:
            with row[slot]:
                st.markdown('<div class="about-arrow">→</div>', unsafe_allow_html=True)
            slot += 1
    st.caption("Plan → Code → Run → Self-Fix repeats automatically until the code runs cleanly or attempts run out.")

    a_stats = agent_stats()
    acols = st.columns(3)
    agent_kpis = [
        (str(a_stats["total_runs"]), "Agent Runs Logged", "All students, all time"),
        (str(a_stats["success_runs"]), "Self-Solved", "Reached the goal automatically"),
        (f"{a_stats['success_rate']}%", "Success Rate", "Illustrative, live from history"),
    ]
    for col, (num, label, sub) in zip(acols, agent_kpis):
        with col:
            st.markdown(
                f'<div class="about-kpi"><div class="num">{num}</div>'
                f'<div class="label">{label}</div><div class="sub">{sub}</div></div>',
                unsafe_allow_html=True
            )

    st.markdown("### 🧑‍🏫 Teacher / Evaluator View")
    teacher_df = pd.DataFrame([
        ["Learning", "Structured curriculum", "Lesson + video + example + quiz"],
        ["Practice", "Hands-on coding", "Editor + code execution"],
        ["AI", "Programming support", "Explain / Generate / Debug"],
        ["Agentic AI", "Autonomous problem solving", "Goal → Plan → Code → Run → Self-fix loop"],
        ["Assessment", "Knowledge checking", "Difficulty-based quizzes"],
        ["Tracking", "Measure progress", "Accuracy + XP + streak + history"],
        ["OCR", "Screenshot-based help", "Extract code/error text"],
        ["Administration", "Manage platform", "Users + results + resources + announcements"],
    ], columns=["Area", "Purpose", "Implementation"])
    bg_dataframe(teacher_df, hide_index=True, use_container_width=True)

    st.markdown("### ⚙️ Technology Stack")
    tech_df = pd.DataFrame([
        ["UI", "Streamlit", "Application interface"],
        ["Language", "Python", "Main implementation"],
        ["Database", "SQLite", "Application data"],
        ["AI General", GENERAL_MODEL, "General / learning assistance"],
        ["AI Coding", CODER_MODEL, "Programming assistance"],
        ["AI Vision", VISION_MODEL, "Vision-based assistance"],
        ["Agentic AI", f"{CODER_MODEL} + {GENERAL_MODEL}", "Autonomous plan → code → run → self-fix loop"],
        ["OCR", "RapidOCR + optional Tesseract", "Screenshot text extraction"],
        ["Data / Charts", "Pandas + Matplotlib + Plotly", "Tables and visual analytics"],
        ["API", "FastAPI", "Separate API implementation"],
        ["Execution", "Piston API", "Run supported code"],
    ], columns=["Layer", "Technology", "Purpose"])
    bg_dataframe(tech_df, hide_index=True, use_container_width=True)

    left, right = st.columns(2)
    with left:
        st.markdown("### 🤖 AI Mentor")
        st.markdown("""
        <div class="about-card">
            <h3>Input → AI → Output</h3>
            <p><b>Input:</b> Question / code / programming problem</p>
            <p><b>AI:</b> General or coding model</p>
            <p><b>Output:</b> Explanation / code / debugging help</p>
        </div>
        """, unsafe_allow_html=True)

    with right:
        st.markdown("### 📷 OCR Assistance")
        st.markdown("""
        <div class="about-card">
            <h3>Screenshot → OCR → Help</h3>
            <p><b>1.</b> Student uploads screenshot</p>
            <p><b>2.</b> OCR extracts visible text</p>
            <p><b>3.</b> Extracted code/error can be used for assistance</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("### 📈 Learning & Assessment Logic")
    logic_df = pd.DataFrame([
        ["1", "Select language", "Python / C / C++ / Java / JavaScript"],
        ["2", "Study", "Lesson + video + example"],
        ["3", "Practice", "Run code"],
        ["4", "Get help", "AI Mentor / OCR"],
        ["5", "Assessment", "Difficulty-based quiz"],
        ["6", "Pass ≥ 70%", "Complete / unlock next unit"],
        ["7", "Track", "XP + accuracy + streak + history"],
    ], columns=["Step", "Action", "Result"])
    bg_dataframe(logic_df, hide_index=True, use_container_width=True)

    st.markdown("### 🗄️ Data Managed by the Application")
    db_df = pd.DataFrame([
        ["Users", "Accounts, roles and selected language"],
        ["Quiz Results", "Scores, accuracy, XP and dates"],
        ["Certificates", "Course, accuracy and certification records"],
        ["Unit Progress", "Language, completed units and accuracy"],
        ["Resources", "Learning links and categories"],
        ["Announcements", "Admin-created platform messages"],
        ["Agent Runs", "Autonomous coding goals, attempts, final code and success status"],
    ], columns=["Data", "Purpose"])
    bg_dataframe(db_df, hide_index=True, use_container_width=True)

    st.markdown("### 📊 Project Scope")
    scope_df = pd.DataFrame({
        "Area": ["Learning", "Coding", "AI", "Agentic AI", "Assessment", "Progress", "Admin", "OCR"],
        "Features": [5, 4, 4, 3, 4, 5, 5, 2],
    }).set_index("Area")
    bg_bar_chart(scope_df, height=280, use_container_width=True)
    st.caption("Illustrative view of feature areas, not live usage statistics.")

    st.markdown("### 💡 In One Line")
    st.markdown("""
    <div class="about-hero" style="margin-bottom:0;">
        <h1 style="font-size:1.45rem;">Learn + Code + AI + Agentic AI + Quiz + Progress</h1>
        <p>One integrated platform for programming learning and management.</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)


def page_a_settings():
    st.markdown("## ⚙️ Admin Settings")
    st.markdown(
        f"""<div class='profile-head'><div style='font-size:44px'>🛡️</div>
        <div><b style='font-size:1.15rem'>{ss.user['name']}</b><br>
        <span class='admin-badge'>ADMIN</span> · ✉️ {ss.user.get('email', 'N/A')}</div></div>""",
        unsafe_allow_html=True,
    )
    st.caption(f"General: `{GENERAL_MODEL}` · Coder: `{CODER_MODEL}` · Vision: `{VISION_MODEL}`")
    st.divider()
    st.warning("️ Danger Zone")
    if st.button("🗑 Reset all quiz data"):
        q("DELETE FROM quiz_results")
        q("DELETE FROM certificates")
        q("DELETE FROM unit_progress")
        st.success("✅ Data cleared")
        st.rerun()
    st.divider()
    if st.button("🚪 Logout", type="primary"):
        ss.user = None
        ss.is_admin = False
        ss.page = "splash"
        st.rerun()

# ----------------------------- SIDEBAR / ROUTER -----------------------------
STU_NAV = {
    "dashboard": "🏠 Dashboard",
    "language":  "🌐 Language Select",
    "learn":     "🎓 Learning Path (Units)",
    "editor":    "💻 Code Editor",
    "mentor":    "🤖 AI Mentor",
    "agent":     "🧠 Agentic AI (Auto-Coder)",
    "quiz":      "❓ Quiz",
    "history":   "🕘 History",
    "progress":  "📊 Progress / Certificate",
    "resources": "📚 Resources",
    "settings":  "⚙️ Settings → Logout",
}
ADM_NAV = {
    "a_dashboard":  "📊 Dashboard",
    "a_users":      "👥 User Management",
    "a_quiz":       "❓ Quiz History",
    "a_certs":      "🏆 Scores & Certification",
    "a_resources":  "📚 Resources",
    "a_announcements": "📢 Announcements",
    "a_about":       "ℹ️ About",
    "a_settings":   "⚙️ Settings → Logout",
}
PAGES = {
    "dashboard":    page_dashboard,
    "language":     page_language,
    "learn":        page_learn,
    "editor":       page_editor,
    "mentor":       page_mentor,
    "agent":        page_agent,
    "quiz":         page_quiz,
    "history":      page_history,
    "progress":     page_progress,
    "resources":    page_resources,
    "settings":     page_settings,
    "a_dashboard":  page_a_dashboard,
    "a_users":      page_a_users,
    "a_quiz":       page_a_quiz,
    "a_certs":      page_a_certs,
    "a_resources":  page_a_resources,
    "a_announcements": page_a_announcements,
    "a_about":       page_a_about,
    "a_settings":   page_a_settings,
}

def sidebar():
    NAV = ADM_NAV if ss.is_admin else STU_NAV
    with st.sidebar:
        if ss.is_admin:
            st.markdown("# ️ Admin Panel")
        else:
            st.markdown("## 🤖 AI Coding Mentor")
        for key, label in NAV.items():
            is_active = (ss.page == key)
            btn_type = "primary" if is_active else "secondary"
            if st.button(label, key=f"nav_{key}", use_container_width=True, type=btn_type):
                if ss.page != key:
                    ss.page = key
                    st.rerun()
        st.divider()
        badge = "<span class='admin-badge'>ADMIN</span>" if ss.is_admin else "🎓 Student"
        st.caption(f" {html.escape(str(ss.user['name']))} — {badge}", unsafe_allow_html=True)

def main():
    st.set_page_config(page_title="AI Coding Mentor", page_icon="🤖", layout="wide")
    db_init()
    init_state()
    css()
    if ss.user is None:
        if ss.page == "signup":
            page_signup()
        elif ss.page == "login":
            page_login()
        else:
            page_splash()
        return
    sidebar()
    PAGES.get(ss.page, page_dashboard)()

if __name__ == "__main__":
    main()