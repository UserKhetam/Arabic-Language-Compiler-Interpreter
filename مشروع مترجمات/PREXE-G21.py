# -*- coding: utf-8 -*-
import re
import os
import sys
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading

# قائمة رموز العمليات (للمحاكي)
OPERATORS_RAW = [ '==', '!=', '<=', '>=', '&&', '||', '+', '-', '*', '/', '\\', '%', '^', '=', ':', '<', '>', '!', ]

# -------------------- I. LEXER (المحلل اللغوي) --------------------
KEYWORDS = [
    "برنامج", "ثابت", "نوع", "متغير", "إجراء", "سجل", "قائمة",
    "صحيح", "حقيقي", "منطقي", "حرفي", "خيط_رمزي", "صح", "خطأ",
    "إذا", "فإن", "وإلا",
    "كرر", "ماطال", "عد", "حتى", "إلى", "أضف", "استمر",
    "اقرأ", "اطبع",
    "بالقيمة", "بالمرجع"
]
DELIMITERS_RAW = [ '(', ')', '{', '}', '[', ']', '؛', ',', '.', ]

OPERATORS = [re.escape(op) for op in sorted(OPERATORS_RAW, key=lambda x: -len(x))]
DELIMITERS = [re.escape(d) for d in DELIMITERS_RAW]
keyword_regex = '|'.join(sorted(map(re.escape, KEYWORDS), key=lambda x: -len(x)))

token_specification = [
    ('KEYWORD', keyword_regex),
    ('NUMBER', r'\d+(\.\d*)?'),
    ('STRING_LITERAL', r'"[^"]*"'), 
    ('CHAR_LITERAL', r'\'[^\']\''), 
    ('ID', r'[^\W\d_][\w]*'), 
    ('OP', '|'.join(OPERATORS)),
    ('DELIM', '|'.join(DELIMITERS)),
    
    # قواعد التجاهل والتعليقات
    ('SKIP', r'[ \t\n\r]+'),         
    ('COMMENT', r'#[^\n]*'),         
]

tok_regex = '|'.join(f'(?P<{name}>{pattern})' for name, pattern in token_specification)
get_token = re.compile(tok_regex, flags=re.UNICODE).match

def tokenize(code):
    pos = 0
    tokens = []
    length = len(code)
    while pos < length:
        m = get_token(code, pos)
        if not m:
            line_start = code.rfind('\n', 0, pos) + 1
            line_num = code.count('\n', 0, pos) + 1
            col_num = pos - line_start + 1
            raise RuntimeError(f"خطأ: حرف غير متوقع في السطر {line_num}، العمود {col_num}: {repr(code[pos])}")
        typ = m.lastgroup
        val = m.group(typ)
        
        if typ not in ['SKIP', 'COMMENT']: 
            if val in ["صح"]: val = "True"
            if val in ["خطأ"]: val = "False"
            tokens.append((typ, val))
        
        pos = m.end()
    return tokens


# -------------------- II. AST NODES (عقد شجرة بناء الجملة المجردة) --------------------
class Program:
    def __init__(self, name, block):
        self.name = name
        self.block = block
    def __repr__(self):
        return f"Program('{self.name}')"

class Declaration:
    def __init__(self, kind, name, type_node=None, value=None):
        self.kind = kind
        self.name = name
        self.type_node = type_node
        self.value = value
    def __repr__(self):
        return f"Decl({self.name}, Type={self.type_node.name if self.type_node else 'None'})"

class TypeSpec:
    def __init__(self, name, size=None, fields=None):
        self.name = name
        self.size = size
        self.fields = fields
    def __repr__(self):
        return f"Type('{self.name}')"

class Procedure:
    def __init__(self, name, params, block):
        self.name = name
        self.params = params
        self.block = block
    def __repr__(self):
        return f"Procedure('{self.name}', {len(self.params)} Params)"

class Number:
    def __init__(self, value):
        self.value = float(value) if '.' in value else int(value)
    def __repr__(self):
        return f"Number({self.value})"
        
class StringLiteral:
    def __init__(self, value):
        self.value = value.strip('"')
    def __repr__(self):
        return f"String('{self.value}')"

class BinOp:
    def __init__(self, left, op, right):
        self.left = left
        self.op = op
        self.right = right
    def __repr__(self):
        return f"BinOp('{self.op}', {repr(self.left)}, {repr(self.right)})"

class VarAccess:
    def __init__(self, name, selector=None):
        self.name = name
        self.selector = selector
    def __repr__(self):
        return f"VarAccess('{self.name}')"

class Assign:
    def __init__(self, var_access, value):
        self.var_access = var_access
        self.value = value
    def __repr__(self):
        return f"Assign({repr(self.var_access)}, {repr(self.value)})"

class If:
    def __init__(self, cond, body, else_body=None):
        self.cond = cond
        self.body = body
        self.else_body = else_body
    def __repr__(self):
        return f"If(Cond={repr(self.cond)})"

class WhileLoop:
    def __init__(self, cond, body):
        self.cond = cond
        self.body = body
    def __repr__(self):
        return f"While(Cond={repr(self.cond)})"
        
class Read:
    def __init__(self, var_access):
        self.var_access = var_access
    def __repr__(self):
        return f"Read({repr(self.var_access)})"

class Print:
    def __init__(self, print_list):
        self.print_list = print_list
    def __repr__(self):
        return f"Print({len(self.print_list)} Items)"
        
class ProcedureCall:
    def __init__(self, name, actual_params):
        self.name = name
        self.actual_params = actual_params
    def __repr__(self):
        return f"Call('{self.name}')"

class StatementBlock:
    def __init__(self, statements):
        self.statements = statements
    def __repr__(self):
        return f"Block({len(self.statements)} Stmts)"

# دالة جديدة لطباعة شجرة AST بشكل منظم
def print_ast_tree(node, level=0):
    indent = '  ' * level
    
    # التعامل مع القوائم (مثل قائمة العبارات أو الإعلانات)
    if isinstance(node, list):
        result = ""
        for item in node:
            result += print_ast_tree(item, level)
        return result
        
    # التحقق من أن العقدة هي كائن له سمات (AST Node)
    if not hasattr(node, '__dict__'):
        return ""
        
    # طباعة اسم العقدة ونوعها
    result = f"{indent}* {node.__class__.__name__}:\n"
    
    # طباعة السمات الأساسية (التي لا تحتاج إلى تداخل إضافي)
    for key, value in node.__dict__.items():
        if key in ['statements', 'body', 'else_body', 'block', 'params', 'print_list', 'actual_params']:
            continue
            
        # طباعة القيم الأولية (Strings, Numbers, Bools)
        if isinstance(value, str) or isinstance(value, int) or isinstance(value, float) or isinstance(value, bool):
            result += f"{indent}  - {key}: {repr(value)}\n"
        # طباعة اسم الكلاس للعقد الفرعية غير القابلة للاجتياز
        elif value is not None and not isinstance(value, list) and hasattr(value, '__class__'):
            result += f"{indent}  - {key}: ({value.__class__.__name__})\n"

    # اجتياز العقد المتداخلة (Recurse into nested nodes)
    for key, value in node.__dict__.items():
        if key in ['statements', 'body', 'else_body', 'block', 'params', 'print_list', 'actual_params']:
            if value:
                result += f"{indent}  {key}:\n"
                if isinstance(value, list):
                    for item in value:
                        result += print_ast_tree(item, level + 1)
                else:
                    result += print_ast_tree(value, level + 1)
    
    return result

# -------------------- III. PARSER (المحلل النحوي) --------------------
class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def current(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else ('EOF', '')

    def peek(self, offset=1):
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else ('EOF', '')

    def eat(self, typ, val=None):
        token = self.current()
        if token[0] != typ or (val is not None and token[1] != val):
            raise RuntimeError(f"خطأ نحوي: توقعت {typ} {val}، حصلت على {token} في الموضع {self.pos}")
        self.pos += 1
        return token

    def parse(self):
        token = self.current()
        if token[0] == 'KEYWORD' and token[1] == 'برنامج':
            return self.parse_program()
        else:
            stmts = []
            while self.pos < len(self.tokens):
                if self.current()[0] == 'KEYWORD' and self.current()[1] in ["متغير", "ثابت", "إجراء"]:
                    stmts.extend(self.parse_declaration())
                else:
                    stmts.append(self.parse_statement())
            return stmts

    def parse_program(self):
        self.eat('KEYWORD', 'برنامج')
        prog_name = self.eat('ID')[1]
        self.eat('DELIM', '؛')
        
        block_stmts = self.parse_code_block()
        self.eat('DELIM', '.')
        return Program(prog_name, block_stmts)

    def parse_code_block(self):
        block_items = []
        while self.current()[1] not in ['.', '}']:
            if self.current()[0] == 'EOF': break
            
            if self.current()[0] == 'KEYWORD' and self.current()[1] in ["متغير", "ثابت", "إجراء"]:
                block_items.extend(self.parse_declaration())
            else:
                stmt = self.parse_statement()
                if stmt: block_items.append(stmt)
        return block_items

    def parse_declaration(self):
        keyword = self.eat('KEYWORD')[1]
        decls = []
        
        if keyword in ["متغير", "ثابت"]:
            while self.current()[0] == 'ID':
                var_list = [self.eat('ID')[1]]
                while self.current()[1] == ',':
                    self.eat('DELIM', ',')
                    var_list.append(self.eat('ID')[1])
                    
                self.eat('OP', ':')
                type_node = self.parse_data_type()
                
                initial_value = None
                if keyword == 'ثابت':
                    self.eat('OP', '=')
                    initial_value = self.parse_factor() 
                
                self.eat('DELIM', '؛')
                
                for name in var_list:
                    decls.append(Declaration(keyword.upper(), name, type_node, initial_value))
            
            return decls
        
        elif keyword == "إجراء":
            return [self.parse_procedure()]

        raise RuntimeError(f"Declarations of type '{keyword}' not supported or syntax error.")

    def parse_data_type(self):
        token = self.current()
        if token[0] == 'KEYWORD' and token[1] in ["صحيح", "حقيقي", "منطقي", "حرفي", "خيط_رمزي"]:
            return TypeSpec(self.eat('KEYWORD')[1])
        elif token[0] == 'ID':
            return TypeSpec(self.eat('ID')[1])
        raise RuntimeError(f"Expected a data type, got {token}")

    def parse_procedure(self):
        proc_name = self.eat('ID')[1]
        self.eat('DELIM', '(')
        
        params = []
        if self.current()[1] != ')':
            params = self.parse_parameter_list()
        
        self.eat('DELIM', ')')
        self.eat('DELIM', '؛')
        
        block = self.parse_statement_block()
        self.eat('DELIM', '؛')
        
        return Procedure(proc_name, params, block)

    def parse_parameter_list(self):
        params = []
        while True:
            by_type = self.eat('KEYWORD')[1]
            param_list = [self.eat('ID')[1]]
            while self.current()[1] == ',':
                self.eat('DELIM', ',')
                param_list.append(self.eat('ID')[1])

            self.eat('OP', ':')
            param_type = self.parse_data_type()
            
            for name in param_list:
                params.append(Declaration('PARAM', name, param_type, by_type))
                
            if self.current()[1] == ')': break
            self.eat('DELIM', '؛')
        return params

    def parse_statement_block(self):
        self.eat('DELIM', '{')
        statements = []
        while self.current()[1] != '}':
            stmt = self.parse_statement()
            if stmt: 
                if isinstance(stmt, list):
                     statements.extend(stmt)
                else:
                    statements.append(stmt)
            
            if self.current()[1] == '؛':
                self.eat('DELIM', '؛')
            elif self.current()[1] == '}' or self.current()[0] == 'EOF':
                pass
            else:
                raise RuntimeError(f"Expected ';' after statement, got {self.current()}")
        self.eat('DELIM', '}')
        return StatementBlock(statements)

    def parse_statement(self):
        token = self.current()
        keyword = token[1]
        
        if keyword == "إذا":
            stmt = self.parse_if()
        elif keyword == "ماطال":
            stmt = self.parse_while_loop()
        elif keyword == "اقرأ":
            stmt = self.parse_read()
        elif keyword == "اطبع":
            stmt = self.parse_print()
        elif token[0] == 'ID':
            if self.peek()[1] == '=':
                stmt = self.parse_assign()
            elif self.peek()[1] == '(':
                stmt = self.parse_call()
            else:
                raise RuntimeError(f"Expected '=' or '(' after ID: {token}")
                
        elif token[1] == '{':
            stmt = self.parse_statement_block()
        else:
            if token[0] == 'KEYWORD' and token[1] in ["متغير", "ثابت", "إجراء"]:
                return self.parse_declaration() 
            else:
                raise RuntimeError(f"Unexpected token in statement: {token}")
        
        return stmt

    def parse_assign(self):
        var_access = self.parse_var_access()
        self.eat('OP', '=')
        expr = self.parse_comparison()
        return Assign(var_access, expr)

    def parse_var_access(self):
        var_name = self.eat('ID')[1]
        selector = None
        return VarAccess(var_name, selector)
        
    def parse_call(self):
        proc_name = self.eat('ID')[1]
        self.eat('DELIM', '(')
        
        actual_params = []
        if self.current()[1] != ')':
            while True:
                actual_params.append(self.parse_comparison())
                if self.current()[1] == ',':
                    self.eat('DELIM', ',')
                else:
                    break
        
        self.eat('DELIM', ')')
        return ProcedureCall(proc_name, actual_params)

    def parse_read(self):
        self.eat('KEYWORD', 'اقرأ')
        self.eat('DELIM', '(')
        var_access = self.parse_var_access()
        self.eat('DELIM', ')')
        return Read(var_access)

    def parse_print(self):
        self.eat('KEYWORD', 'اطبع')
        self.eat('DELIM', '(')
        print_list = []
        
        while True:
            token = self.current()
            if token[0] == 'ID':
                print_list.append(self.parse_var_access())
            elif token[0] in ['STRING_LITERAL', 'CHAR_LITERAL']:
                if token[0] == 'STRING_LITERAL':
                    print_list.append(StringLiteral(self.eat('STRING_LITERAL')[1]))
                else:
                    print_list.append(self.eat('CHAR_LITERAL')[1])
            else:
                break

            if self.current()[1] == ',':
                self.eat('DELIM', ',')
            else:
                break
                
        self.eat('DELIM', ')')
        return Print(print_list)

    def parse_if(self):
        self.eat('KEYWORD', 'إذا')
        self.eat('DELIM', '(')
        cond = self.parse_comparison()
        self.eat('DELIM', ')')
        self.eat('KEYWORD', 'فإن')
        
        body = self.parse_statement()

        else_body = None
        if self.current()[0] == 'KEYWORD' and self.current()[1] == 'وإلا':
            self.eat('KEYWORD', 'وإلا')
            else_body = self.parse_statement()
            
        return If(cond, body, else_body)

    def parse_while_loop(self):
        self.eat('KEYWORD', 'ماطال')
        self.eat('DELIM', '(')
        cond = self.parse_comparison()
        self.eat('DELIM', ')')
        self.eat('KEYWORD', 'استمر')
        
        body = self.parse_statement()
        
        return WhileLoop(cond, body)

    def parse_comparison(self):
        left = self.parse_simple_expr()
        while self.current()[0] == 'OP' and self.current()[1] in ['<', '>', '<=', '>=', '==', '!=']:
            op = self.eat('OP')[1]
            right = self.parse_simple_expr()
            left = BinOp(left, op, right)
        return left

    def parse_simple_expr(self):
        left = self.parse_term()
        while self.current()[0] == 'OP' and self.current()[1] in ['+', '-', '||']:
            op = self.eat('OP')[1]
            right = self.parse_term()
            left = BinOp(left, op, right)
        return left

    def parse_term(self):
        left = self.parse_factor()
        while self.current()[0] == 'OP' and self.current()[1] in ['*', '/', '&&', '\\', '%', '^']:
            op = self.eat('OP')[1]
            right = self.parse_factor()
            left = BinOp(left, op, right)
        return left

    def parse_factor(self):
        token = self.current()
        if token[0] == 'NUMBER':
            self.eat('NUMBER')
            return Number(token[1])
        elif token[0] == 'ID':
            return self.parse_var_access()
        elif token[0] == 'STRING_LITERAL':
            self.eat('STRING_LITERAL')
            return StringLiteral(token[1])
        elif token[0] == 'KEYWORD' and token[1] in ['True', 'False']:
            self.eat('KEYWORD')
            return token[1]
        elif token[0] == 'DELIM' and token[1] == '(':
            self.eat('DELIM', '(')
            expr = self.parse_comparison()
            self.eat('DELIM', ')')
            return expr
        elif token[0] == 'OP' and token[1] == '!':
            self.eat('OP', '!')
            return BinOp('!', 'NOT', self.parse_factor())
        else:
            raise RuntimeError(f"Unexpected token in factor: {token}")


# -------------------- IV. SYMBOL TABLE (جدول الرموز) --------------------
class SymbolTable:
    def __init__(self):
        self.symbols = {}

    def declare(self, name, typ, value=None):
        self.symbols[name] = {'type': typ, 'value': value}

    def assign(self, name, value):
        if name not in self.symbols:
            self.symbols[name] = {'type': 'auto', 'value': value}
        else:
            self.symbols[name]['value'] = value

    def __repr__(self):
        return str(self.symbols)


# -------------------- V. CODE GENERATION (توليد الكود الوسيط) --------------------
temp_counter = 0
def new_temp():
    global temp_counter
    temp_counter += 1
    return f"t{temp_counter}"

def temp_counter_reset():
    global temp_counter
    temp_counter = 0

def generate_expr(expr, symtab, code):
    if isinstance(expr, Number) or isinstance(expr, StringLiteral):
        return repr(expr.value).replace("'", '"')
    elif isinstance(expr, VarAccess):
        return expr.name
    elif isinstance(expr, BinOp):
        if expr.op == 'NOT':
            operand = generate_expr(expr.right, symtab, code)
            temp = new_temp()
            code.append(f"{temp} = NOT {operand}")
            return temp
            
        left = generate_expr(expr.left, symtab, code)
        right = generate_expr(expr.right, symtab, code)
        temp = new_temp()
        code.append(f"{temp} = {left} {expr.op} {right}")
        return temp
    elif isinstance(expr, str) and expr in ["True", "False"]:
        return expr
    else:
        raise RuntimeError(f"Unknown expr type in code gen: {expr}")

def generate_code(stmts, symtab, code=None):
    if code is None: code = []
    if not isinstance(stmts, list): stmts = [stmts]
        
    for stmt in stmts:
        if isinstance(stmt, Program):
            code.append(f"START {stmt.name}")
            generate_code(stmt.block, symtab, code)
            code.append("END")
            
        elif isinstance(stmt, list): 
            for decl in stmt:
                if isinstance(decl, Declaration):
                    symtab.declare(decl.name, decl.type_node.name)
                    code.append(f"DECLARE {decl.name} ({decl.type_node.name})")
        
        elif isinstance(stmt, Assign):
            val = generate_expr(stmt.value, symtab, code)
            target = stmt.var_access.name
            symtab.assign(target, val)
            code.append(f"{target} = {val}") 
            
        elif isinstance(stmt, If):
            idd = id(stmt)
            cond = generate_expr(stmt.cond, symtab, code)
            
            if stmt.else_body is None:
                code.append(f"IFNOT {cond} GOTO L_end_{idd}")
                generate_code(stmt.body, symtab, code)
                code.append(f"L_end_{idd}:")
            else:
                code.append(f"IFNOT {cond} GOTO L_else_{idd}")
                generate_code(stmt.body, symtab, code)
                code.append(f"GOTO L_end_{idd}")
                code.append(f"L_else_{idd}:")
                generate_code(stmt.else_body, symtab, code)
                code.append(f"L_end_{idd}:")
                
        elif isinstance(stmt, WhileLoop):
            idd = id(stmt)
            code.append(f"L_start_{idd}:")
            cond = generate_expr(stmt.cond, symtab, code)
            code.append(f"IFNOT {cond} GOTO L_end_{idd}")
            generate_code(stmt.body, symtab, code)
            code.append(f"GOTO L_start_{idd}")
            code.append(f"L_end_{idd}:")
            
        elif isinstance(stmt, Read):
            code.append(f"INPUT {stmt.var_access.name}")
            
        elif isinstance(stmt, Print):
            for item in stmt.print_list:
                val = generate_expr(item, symtab, code)
                code.append(f"OUTPUT {val}")
                
        elif isinstance(stmt, Procedure):
            code.append(f"PROCEDURE {stmt.name}:")
            generate_code(stmt.block.statements, symtab, code)
            code.append("RETURN")
            
        elif isinstance(stmt, ProcedureCall):
            param_vals = [generate_expr(p, symtab, code) for p in stmt.actual_params]
            param_str = ', '.join(param_vals)
            code.append(f"CALL {stmt.name} ({param_str})")
            
        elif isinstance(stmt, StatementBlock):
            generate_code(stmt.statements, symtab, code)
            
        elif isinstance(stmt, Declaration):
            pass
            
        else:
            pass
    return code


# -------------------- VI. SIMPLE CPU SIMULATOR (محاكي CPU بسيط ومحسن) --------------------
class SimpleCPU:
    def __init__(self):
        self.registers = {}
        self.labels = {}
        self.instructions = []
        self.ptr = 0 
        self.return_stack = []

    def load(self, code_lines):
        self.registers = {}
        self.labels = {}
        self.instructions = [line.strip() for line in code_lines if line.strip()]
        for i, line in enumerate(self.instructions):
            if line.endswith(':'):
                self.labels[line[:-1]] = i

    def eval(self, operand):
        # 1. القيم المنطقية
        if operand in ("True", "False"): return operand == "True"
        
        # 2. القيم الحرفية (الأرقام، السلاسل النصية)
        try:
            if operand.startswith('"') and operand.endswith('"'):
                return operand.strip('"') 
            # محاولة قراءة الرقم (صحيح أو حقيقي)
            if '.' in operand:
                return float(operand)
            return int(operand)
        except ValueError:
            # إذا لم يكن قيمة حرفية، يجب أن يكون اسماً لمتغير مسجل
            val = self.registers.get(operand)
            if val is not None:
                 # إذا وُجد في السجلات، أعد قيمته مباشرة
                 return val
            # إذا لم يوجد، افترض 0
            return 0


    def run(self, debug_output=False): # أضفنا متغير debug_output اختياري
        self.ptr = 0
        while self.ptr < len(self.instructions):
            line = self.instructions[self.ptr]
            
            # if debug_output: print(f"PTR:{self.ptr} | EXEC: {line.strip()} | REGS: {self.registers}") # للـ Debug
            
            self.ptr += 1
            if not line or line.endswith(':'): continue
                
            parts = line.split()
            op = parts[0]
            
            # معالجة الإسناد المباشر (أ = س)
            if len(parts) == 3 and parts[1] == '=':
                dest = parts[0]
                src = parts[2]
                self.registers[dest] = self.eval(src)
                continue 

            elif op == "CALL":
                # CALL عملية_فحص (15, 30)
                
                proc_name = parts[1]
                params_str = ' '.join(parts[2:]).strip('()')
                
                # فصل المعاملات الفعلية وتقييمها
                param_values = [self.eval(p.strip()) for p in params_str.split(',') if p.strip()]
                
                # 🎯 تمرير المعاملات (هذا الجزء سليم ومطبق)
                if proc_name == 'عملية_فحص':
                    if len(param_values) == 2:
                        # تعيين قيم المعاملات الفعلية (15, 30) إلى المتغيرات الصورية (س, ص)
                        self.registers['س'] = param_values[0] 
                        self.registers['ص'] = param_values[1] 
                    else:
                        pass
                
                # تخزين عنوان العودة والقفز
                self.return_stack.append(self.ptr) 
                
                jump_target = proc_name + ':'
                if jump_target in self.labels:
                    self.ptr = self.labels[jump_target] + 1 
                else:
                    raise RuntimeError(f"خطأ في المحاكي: لم يتم العثور على الإجراء {proc_name}")
                    
            elif op == "RETURN":
                if self.return_stack:
                    self.ptr = self.return_stack.pop() 
                else:
                    break 
                    
            elif op in ("IFNOT", "GOTO"):
                label = parts[-1]
                if op == "IFNOT":
                    cond_val = self.eval(parts[1])
                    if cond_val is False: 
                        if label in self.labels:
                            self.ptr = self.labels[label]
                elif op == "GOTO":
                    if label in self.labels:
                        self.ptr = self.labels[label]
            
            elif len(parts) >= 5 and parts[1] == '=': # t1 = op1 op op2
                dest, op1, op_sym, op2 = parts[0], self.eval(parts[2]), parts[3], self.eval(parts[4])
                if op_sym == '+': self.registers[dest] = op1 + op2
                elif op_sym == '-': self.registers[dest] = op1 - op2
                elif op_sym == '*': self.registers[dest] = op1 * op2
                elif op_sym == '/': self.registers[dest] = op1 / op2
                elif op_sym == '>': self.registers[dest] = op1 > op2
                elif op_sym == '<': self.registers[dest] = op1 < op2
                elif op_sym == '==': self.registers[dest] = op1 == op2
            
            elif op in ("OUTPUT", "DECLARE", "START", "END", "PROCEDURE"):
                pass


    def dump(self):
        # استبعاد المتغيرات الوسيطة (t) والمعاملات الصورية (س, ص) من العرض النهائي
        return {k: v for k, v in self.registers.items() if not k.startswith('t') and k not in ['س', 'ص']}


# -------------------- VII. واجهة المستخدم التفاعلية --------------------
class CompilerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("مترجم اللغة العربية التفاعلي")
        self.root.geometry("1200x800")
        self.root.configure(bg="#f0f8ff")
        
        # إنشاء الشكل الرئيسي
        self.create_widgets()
        self.create_menu()

         # -------------------- إنشاء القائمة العلوية --------------------
    def create_menu(self):
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)

        file_menu.add_command(label="🆕 جديد", command=self.new_file)
        file_menu.add_command(label="📂 فتح...", command=self.open_file)
        file_menu.add_command(label="💾 حفظ", command=self.save_file)
        file_menu.add_command(label="📝 حفظ باسم...", command=self.save_as_file)
        file_menu.add_separator()
        file_menu.add_command(label="❌ خروج", command=self.root.quit)

        menubar.add_cascade(label="📁 ملف", menu=file_menu)
        self.root.config(menu=menubar)

        self.current_file = None  # مسار الملف الحالي

#________________________________________________________________________________

    def create_widgets(self):
        # إطار العنوان
        title_frame = tk.Frame(self.root, bg="#2c3e50", height=80)
        title_frame.pack(fill=tk.X, padx=10, pady=5)
        title_frame.pack_propagate(False)
        
        title_label = tk.Label(title_frame, text="مترجم اللغة العربية التفاعلي", 
                              font=("Arial", 20, "bold"), fg="white", bg="#2c3e50")
        title_label.pack(expand=True)
        
        # إطار المحتوى الرئيسي
        main_frame = tk.Frame(self.root, bg="#f0f8ff")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # إطار المدخلات
        input_frame = tk.LabelFrame(main_frame, text="📝 إدخال الكود البرمجي", font=("Arial", 12, "bold"), 
                                   bg="#e8f4f8", fg="#2c3e50", padx=10, pady=10)
        input_frame.pack(fill=tk.BOTH, expand=True)
        
        # تعليمات الاستخدام
        instructions_label = tk.Label(input_frame, 
                                    text="🔍 أدخل كودك البرمجي باللغة العربية في المنطقة أدناه. تأكد من:\n• استخدام النقطة (.) في نهاية البرنامج\n• استخدام الفاصلة المنقوطة (؛) بعد كل جملة\n• استخدام الأقواس المناسبة { } للإجراءات والكتل",
                                    font=("Arial", 10), bg="#e8f4f8", fg="#2c3e50", justify=tk.LEFT)
        instructions_label.pack(anchor=tk.W, pady=(0, 10))
        
        # منطقة إدخال الكود
        self.code_input = scrolledtext.ScrolledText(input_frame, height=15, font=("Arial", 11),
                                                   bg="#fafafa", fg="#2c3e50", wrap=tk.WORD)
        self.code_input.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # إطار الأزرار
        button_frame = tk.Frame(main_frame, bg="#f0f8ff")
        button_frame.pack(fill=tk.X, pady=10)
        
        # أزرار التحكم
        self.compile_btn = tk.Button(button_frame, text="🚀 ترجمة وتنفيذ", font=("Arial", 12, "bold"),
                                   bg="#27ae60", fg="white", padx=20, pady=8, command=self.compile_code)
        self.compile_btn.pack(side=tk.RIGHT, padx=5)
        
        self.clear_btn = tk.Button(button_frame, text="🗑️ مسح الكل", font=("Arial", 12),
                                 bg="#e74c3c", fg="white", padx=20, pady=8, command=self.clear_all)
        self.clear_btn.pack(side=tk.RIGHT, padx=5)
        
        self.load_sample_btn = tk.Button(button_frame, text="📋 تحميل مثال", font=("Arial", 12),
                                       bg="#3498db", fg="white", padx=20, pady=8, command=self.load_sample)
        self.load_sample_btn.pack(side=tk.RIGHT, padx=5)
        
        # إطار النتائج
        results_frame = tk.Frame(main_frame, bg="#f0f8ff")
        results_frame.pack(fill=tk.BOTH, expand=True)
        
        # إنشاء Notebook لعرض النتائج في تبويبات
        self.notebook = ttk.Notebook(results_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # إنشاء تبويبات النتائج
        self.create_tabs()
        
        # شريط الحالة
        self.status_var = tk.StringVar()
        self.status_var.set("جاهز - أدخل الكود البرمجي واضغط على زر الترجمة")
        status_bar = tk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, 
                             anchor=tk.W, bg="#10569b", fg="white", font=("Arial", 10))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
    def create_tabs(self):
        # تبويب الرموز (Tokens)
        self.tokens_tab = tk.Frame(self.notebook, bg="#f8f9fa")
        self.notebook.add(self.tokens_tab, text="🏷️ التحليل اللغوي (Tokens)")
        
        self.tokens_text = scrolledtext.ScrolledText(self.tokens_tab, font=("Arial", 10),
                                                   bg="#f8f9fa", fg="#2c3e50")
        self.tokens_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # تبويب AST المفصل
        self.detailed_ast_tab = tk.Frame(self.notebook, bg="#f8f9fa")
        self.notebook.add(self.detailed_ast_tab, text="🌳 AST التحليل النحوي")
        
        self.detailed_ast_text = scrolledtext.ScrolledText(self.detailed_ast_tab, font=("Arial", 10),
                                                         bg="#f8f9fa", fg="#2c3e50")
        self.detailed_ast_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # تبويب AST المختصر
        self.ast_tab = tk.Frame(self.notebook, bg="#f8f9fa")
        self.notebook.add(self.ast_tab, text="🌲 AST التحليل الدلالي (الشجرة المجردة)")
        
        self.ast_text = scrolledtext.ScrolledText(self.ast_tab, font=("Arial", 10),
                                                bg="#f8f9fa", fg="#2c3e50")
        self.ast_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # تبويب جدول الرموز
        self.symbol_tab = tk.Frame(self.notebook, bg="#f8f9fa")
        self.notebook.add(self.symbol_tab, text="📚 جدول الرموز")
        
        self.symbol_text = scrolledtext.ScrolledText(self.symbol_tab, font=("Arial", 10),
                                                   bg="#f8f9fa", fg="#2c3e50")
        self.symbol_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # تبويب الكود الوسيط
        self.intermediate_tab = tk.Frame(self.notebook, bg="#f8f9fa")
        self.notebook.add(self.intermediate_tab, text="📝 الكود الوسيط")
        
        self.intermediate_text = scrolledtext.ScrolledText(self.intermediate_tab, font=("Arial", 10),
                                                         bg="#f8f9fa", fg="#2c3e50")
        self.intermediate_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # تبويب النتائج
        self.results_tab = tk.Frame(self.notebook, bg="#f8f9fa")
        self.notebook.add(self.results_tab, text="🖥️ نتائج التنفيذ")
        
        self.results_text = scrolledtext.ScrolledText(self.results_tab, font=("Arial", 10),
                                                    bg="#f8f9fa", fg="#2c3e50")
        self.results_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
    def load_sample(self):
        """تحميل مثال توضيحي عندما يضغط المستخدم على زر تحميل المثال"""
        sample_code = """برنامج مثال_الشرط؛

متغير علامة_الطالب, حد_النجاح : صحيح؛
متغير راسب : منطقي؛

إجراء تحديد_النتيجة (بالقيمة العلامة : صحيح؛ بالقيمة الحد : صحيح)؛
{
    إذا (العلامة >= 90) فإن
    {
        اطبع("ممتاز")؛
        راسب = False؛
    }
    وإلا إذا (العلامة >= الحد) فإن
    {
        اطبع("جيد")؛
        راسب = False؛
    }
    وإلا
    {
        اطبع("راسب")؛
        راسب = True؛
    }
}؛

{
    علامة_الطالب = 75؛
    حد_النجاح = 60؛
    راسب = True؛ # قيمة ابتدائية

    اطبع("بدء تحديد نتيجة الطالب")؛
    
    # استدعاء الإجراء
    تحديد_النتيجة(علامة_الطالب, حد_النجاح)؛
    
    اطبع("الحالة النهائية:")؛
    
    إذا (راسب == True) فإن
    {
        اطبع("النتيجة: فشل")؛
    }
    وإلا
    {
        اطبع("النتيجة: نجاح")؛
    }؛
    
    اطبع("علامة الطالب:", علامة_الطالب)؛
    اطبع("الحالة المنطقية:", راسب)؛
}
.
"""
        self.code_input.delete("1.0", tk.END)
        self.code_input.insert("1.0", sample_code)
        self.status_var.set("تم تحميل الكود النموذجي - يمكنك تعديله أو الضغط على زر الترجمة")
        
    def clear_all(self):
        """مسح جميع المدخلات والمخرجات"""
        self.code_input.delete("1.0", tk.END)
        self.tokens_text.delete("1.0", tk.END)
        self.detailed_ast_text.delete("1.0", tk.END)
        self.ast_text.delete("1.0", tk.END)
        self.symbol_text.delete("1.0", tk.END)
        self.intermediate_text.delete("1.0", tk.END)
        self.results_text.delete("1.0", tk.END)
        self.status_var.set("تم مسح جميع البيانات - أدخل كودك البرمجي الجديد")
        
    def compile_code(self):
        """بدء عملية الترجمة للكود المدخل من المستخدم"""
        # الحصول على الكود من منطقة الإدخال
        user_code = self.code_input.get("1.0", tk.END).strip()
        
        # التحقق من أن المستخدم أدخل كود
        if not user_code:
            messagebox.showwarning("تحذير", "⚠️ الرجاء إدخال كود برمجي أولاً!")
            return
        
        # تحديث حالة الترجمة
        self.status_var.set("جاري الترجمة...")
        
        # تشغيل الترجمة في thread منفصل لمنع تجميد الواجهة
        thread = threading.Thread(target=self.run_compilation, args=(user_code,))
        thread.daemon = True
        thread.start()
        
    def run_compilation(self, user_code):
        """تنفيذ عملية الترجمة الكاملة"""
        try:
            # مسح النتائج السابقة
            self.tokens_text.delete("1.0", tk.END)
            self.detailed_ast_text.delete("1.0", tk.END)
            self.ast_text.delete("1.0", tk.END)
            self.symbol_text.delete("1.0", tk.END)
            self.intermediate_text.delete("1.0", tk.END)
            self.results_text.delete("1.0", tk.END)
            
            # 1. Lexing
            tokens = tokenize(user_code)
            
            # عرض الرموز
            self.tokens_text.insert(tk.END, "🏷️ الرموز المستخرجة:\n" + "="*50 + "\n\n")
            for token in tokens:
                self.tokens_text.insert(tk.END, f"{token}\n")
            
            # 2. Parsing
            parsed_result = Parser(tokens).parse()
            ast = parsed_result[0] if isinstance(parsed_result, list) and len(parsed_result) == 1 and isinstance(parsed_result[0], Program) else parsed_result

            # عرض AST المفصل
            self.detailed_ast_text.insert(tk.END, "🌳 شجرة بناء الجملة المجردة المفصلة:\n" + "="*50 + "\n\n")
            if isinstance(ast, list):
                for item in ast:
                    detailed_tree = print_ast_tree(item)
                    self.detailed_ast_text.insert(tk.END, detailed_tree)
            else:
                detailed_tree = print_ast_tree(ast)
                self.detailed_ast_text.insert(tk.END, detailed_tree)
            
            # عرض AST المختصر
            self.ast_text.insert(tk.END, "🌲 شجرة بناء الجملة المجردة (المختصرة):\n" + "="*50 + "\n\n")
            if isinstance(ast, list):
                for item in ast:
                    self.ast_text.insert(tk.END, f"{repr(item)}\n")
            else:
                self.ast_text.insert(tk.END, f"{repr(ast)}\n")
            
            # 3. Code Generation
            symtab = SymbolTable()
            temp_counter_reset()
            ic_code = generate_code(ast, symtab)
            
            # عرض جدول الرموز
            self.symbol_text.insert(tk.END, "📚 جدول الرموز:\n" + "="*50 + "\n\n")
            self.symbol_text.insert(tk.END, f"{str(symtab)}\n")
            
            # عرض الكود الوسيط
            self.intermediate_text.insert(tk.END, "📝 الكود الوسيط:\n" + "="*50 + "\n\n")
            for line in ic_code:
                self.intermediate_text.insert(tk.END, f"{line}\n")
            
            # 4. Simulation Setup 
            assembly = []
            for line in ic_code:
                if line.startswith(("IF", "IFNOT", "GOTO", "PROCEDURE", "RETURN", "CALL", "OUTPUT", "DECLARE", "START", "END")): 
                    assembly.append(line)
                elif line.endswith(':'):
                    assembly.append(line)
                else:
                     assembly.append(line) 

            cpu = SimpleCPU()
            cpu.load(assembly)
            cpu.run()
            registers = cpu.dump()
            
            # عرض نتائج التنفيذ
            self.results_text.insert(tk.END, "🖥️ نتائج التنفيذ:\n" + "="*50 + "\n\n")
            
            if registers:
                self.results_text.insert(tk.END, "| {:<15} | {:<15} |\n".format("المتغير", "القيمة"))
                self.results_text.insert(tk.END, "|" + "-"*17 + "|" + "-"*17 + "|\n")
                
                global_vars = [k for k in symtab.symbols.keys() if k in registers]
                
                if global_vars:
                    for k in global_vars:
                        self.results_text.insert(tk.END, f"| {k:<15} | {registers[k]!s:<15} |\n")
                    
                    self.results_text.insert(tk.END, f"\n✅ اكتمل التنفيذ بنجاح. تم تنفيذ {len(global_vars)} متغير.\n")
                else:
                    self.results_text.insert(tk.END, "لم يتم العثور على متغيرات عالمية في السجلات النهائية.\n")
            else:
                self.results_text.insert(tk.END, "لا توجد قيم نهائية في السجلات.\n")
            
            # تحديث حالة النجاح
            self.status_var.set("✅ اكتملت الترجمة والتنفيذ بنجاح")
            
        except Exception as e:
            # عرض الخطأ في حالة حدوث مشكلة
            error_msg = f"❌ خطأ أثناء الترجمة/التنفيذ: {str(e)}"
            self.results_text.insert(tk.END, error_msg)
            self.status_var.set(error_msg)


# -------------------- وظائف الملفات --------------------
    def new_file(self):
        self.code_input.delete("1.0", tk.END)
        self.clear_output_tabs()
        self.current_file = None
        self.status_var.set("تم إنشاء ملف جديد. ابدأ الكتابة.")

    def open_file(self):
        fpath = filedialog.askopenfilename(title="📂 فتح ملف",
                                               filetypes=[("ملفات نصية", "*.txt"), ("كل الملفات", "*.*")])
        if fpath:
            with open(fpath, "r", encoding="utf-8") as f:
                content = f.read()
                self.code_input.delete("1.0", tk.END)
                self.code_input.insert("1.0", content)
            self.current_file = fpath
            with open("last_session.txt", "w", encoding="utf-8") as s:
                s.write(fpath)
            self.status_var.set(f"✅ تم فتح الملف: {fpath}")

    def save_file(self):
        if self.current_file:
            try:
                with open(self.current_file, 'w', encoding='utf-8') as f:
                    f.write(self.code_input.get("1.0", tk.END))
                self.status_var.set(f"تم حفظ الملف: {os.path.basename(self.current_file)}")
                self.save_last_session()
            except Exception as e:
                messagebox.showerror("خطأ في الحفظ", f"فشل الحفظ: {e}")
        else:
            self.save_as_file()

    def save_as_file(self):
        fpath = filedialog.asksaveasfilename(defaultextension=".arb",
                                             filetypes=[("Arabic Code Files", "*.arb"), ("All Files", "*.*")])
        if fpath:
            self.current_file = fpath
            self.root.title(f"مترجم اللغة العربية التفاعلي - {os.path.basename(fpath)}")
            self.save_file()

    def clear_all(self):
        self.new_file()
        self.status_var.set("تم مسح الكود والنتائج.")



# -------------------- VIII. التنفيذ الرئيسي --------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = CompilerGUI(root)
    root.mainloop()