"""GF(2^m) arithmetic for EECE 455 Project 2; standard polynomial basis."""
import re
from dataclasses import dataclass

# Bits of each polynomial, including its leading x^m term.
MODULI = {2:0b111,3:0b1101,4:0b11001,5:0b100101,6:0b1000011,7:0b10000011,8:0b100011011}

def polynomial(n: int) -> str:
    if n == 0: return '0'
    return ' + '.join('1' if i==0 else ('x' if i==1 else f'x^{i}') for i in range(n.bit_length()-1,-1,-1) if n>>i&1)

TRACE_LIMIT=64   # largest degree for which the XOR long-division trace is printed
LABEL=12         # width of the label column in worked XOR columns

_SUP=str.maketrans('0123456789','⁰¹²³⁴⁵⁶⁷⁸⁹')
def sup_poly(n):
    """polynomial() with exponents as superscripts, the notation used in class (x⁸ + x⁴ + 1)."""
    return re.sub(r'\^(\d+)',lambda g:g.group(1).translate(_SUP),polynomial(n))
def _term(k): return '1' if k==0 else ('x' if k==1 else 'x'+str(k).translate(_SUP))
def _bits(v,w): return format(v,f'0{w}b')

def poly_divmod(a: int, b: int):
    if b==0: raise ZeroDivisionError('Cannot divide by zero polynomial')
    q=0;r=a
    while r and r.bit_length()>=b.bit_length():
        shift=r.bit_length()-b.bit_length()
        q ^= 1<<shift
        r ^= b<<shift
    return q,r

@dataclass(frozen=True)
class Field:
    m: int
    def __post_init__(self):
        if self.m not in MODULI: raise ValueError('m must be an integer from 2 through 8')
    @property
    def modulus(self): return MODULI[self.m]
    @property
    def max_value(self): return (1<<self.m)-1
    def validate(self, a):
        if not isinstance(a,int) or not 0<=a<=self.max_value:
            raise ValueError(f'Element must be an integer between 0 and {self.max_value}')
        return a
    def reduce(self,a):
        if not isinstance(a,int) or a<0: raise ValueError('Polynomial must be a nonnegative integer')
        return poly_divmod(a,self.modulus)[1]
    def add(self,a,b): return self.validate(a)^self.validate(b)
    def subtract(self,a,b): return self.add(a,b)
    def multiply(self,a,b):
        self.validate(a);self.validate(b)
        raw=0
        for bit in range(self.m):
            if b>>bit&1: raw ^= a<<bit
        return self.reduce(raw)
    def inverse(self,a):
        self.validate(a)
        if a==0: raise ZeroDivisionError('Zero has no multiplicative inverse')
        return self._euclid(a)[0]
    def _euclid(self,a):
        """Extended Euclid on (p(x), a). Returns (inverse, rows); each row is
        (step, quotient q, remainder r, coefficient t) with t·a ≡ r (mod p)."""
        r0,r1=self.modulus,a
        t0,t1=0,1
        rows=[('start',None,r0,t0),('start',None,r1,t1)]
        while r1:
            q,r2=poly_divmod(r0,r1)
            r0,r1=r1,r2
            t0,t1=t1,t0^self._raw_multiply(q,t1)
            if r1: rows.append((str(len(rows)-1),q,r1,t1))
        if r0!=1: raise ValueError('Element is not invertible with this modulus')
        return self.reduce(t0),rows
    @staticmethod
    def _raw_multiply(a,b):
        product=0
        while b:
            if b&1: product^=a
            a<<=1;b>>=1
        return product
    def divide(self,a,b):
        self.validate(a);self.validate(b)
        return self.multiply(a,self.inverse(b))
    # ---- step-by-step explanations -------------------------------------
    # Each entry of the list returned by steps() is one numbered step; an
    # entry may span several lines (worked XOR columns, the Euclid table).
    def _reduction_rows(self,value):
        """Worked long division of value by p(x): XOR in p(x)·x^k until deg < m."""
        m,p=self.m,self.modulus
        if value==0: return ['The value is 0: already reduced, nothing to cancel.']
        if value.bit_length()<=m:
            return [f'Degree {value.bit_length()-1} < {m}: already reduced, nothing to cancel.']
        if value.bit_length()-1>TRACE_LIMIT:
            return [f'(Degree {value.bit_length()-1} > {TRACE_LIMIT}: XOR trace omitted; same procedure as below.)']
        w=value.bit_length()
        rows=[' '*LABEL+_bits(value,w)]
        r=value
        while r.bit_length()>m:
            k=r.bit_length()-1-m
            r^=p<<k
            rows.append(f'{"xor":<4}{"p·"+_term(k):<{LABEL-4}}{_bits(p<<k,w)}')
            rows.append(f'{"=":<{LABEL}}{_bits(r,w)}')
        rows[-1]+=f'   = 0x{r:X}'
        return rows
    def _multiply_steps(self,a,b,a_name='A',b_name='B'):
        raw=self._raw_multiply(a,b)
        w=max(raw.bit_length(),self.m)
        head=f'Carry-less product: for each 1-bit xⁱ of {b_name}, XOR in {a_name}·xⁱ.'
        if b==0: prod=[head,f'{b_name} = 0 has no 1-bits, so the product is 0.']
        else:
            prod=[head]+[f'{"":4}{a_name+"·"+_term(i):<{LABEL-4}}{_bits(a<<i,w)}' for i in range(b.bit_length()) if b>>i&1]
            prod.append(f'{"=":<{LABEL}}{_bits(raw,w)}   (0x{raw:X}, degree {max(raw.bit_length()-1,0)})')
        red=[f'Reduce modulo p(x): cancel the leading term with p(x)·xᵏ while degree ≥ {self.m}.']+self._reduction_rows(raw)
        return self.reduce(raw),['\n'.join(prod),'\n'.join(red)]
    def _inverse_steps(self,a,name='A'):
        if a==0: raise ZeroDivisionError('Zero has no multiplicative inverse')
        inv,rows=self._euclid(a)
        table=[('Step','q(x)','r(x)','t(x)')]
        for step,q,r,t in rows:
            table.append((step,'—' if q is None else sup_poly(q),f'{sup_poly(r)}  (0x{r:X})',f'0x{t:X}'))
        widths=[max(len(row[i]) for row in table) for i in range(4)]
        fmt=lambda row:'  '.join(cell.ljust(widths[i]) for i,cell in enumerate(row)).rstrip()
        out=[f'Extended Euclidean algorithm on p(x) and {name}. Invariant: t·{name} ≡ r (mod p).',
             'Row i: qᵢ = rᵢ₋₂ div rᵢ₋₁,  rᵢ = rᵢ₋₂ mod rᵢ₋₁,  tᵢ = tᵢ₋₂ ⊕ qᵢ·tᵢ₋₁.',
             fmt(table[0]),'  '.join('-'*w for w in widths)]+[fmt(row) for row in table[1:]]
        out.append(f'r reached 1, so {name}⁻¹ = t = {sup_poly(inv)} (0x{inv:X}).')
        return inv,'\n'.join(out)
    def steps(self,operation,a,b=None):
        """Return (result, explanation steps); all operations exact."""
        result=None; lines=[f'Field: GF(2^{self.m})',f'Modulus: p(x) = {polynomial(self.modulus)} (0x{self.modulus:X})']
        if operation=='reduce':
            if not isinstance(a,int) or a<0: raise ValueError('Polynomial must be a nonnegative integer')
            result=self.reduce(a)
            q,_=poly_divmod(a,self.modulus)
            lines += [f'Input polynomial: {polynomial(a)} (0x{a:X})',
                      '\n'.join(['Long division by p(x), XOR only (keep the remainder).']+self._reduction_rows(a)),
                      f'Quotient: {polynomial(q)}',f'Remainder (field element): {polynomial(result)}']
        else:
            self.validate(a)
            lines += [f'A = {polynomial(a)} (0x{a:X}, {a:b})']
            if operation!='inverse':
                if b is None: raise ValueError('B is required')
                self.validate(b);lines.append(f'B = {polynomial(b)} (0x{b:X}, {b:b})')
            if operation in ('add','subtract'):
                result=self.add(a,b);w=self.m
                lines += ['\n'.join(['Addition and subtraction are both coefficient-wise XOR (1 + 1 = 0, and -1 = +1).',
                                     f'{"":4}{"A":<{LABEL-4}}{_bits(a,w)}',f'{"xor":<4}{"B":<{LABEL-4}}{_bits(b,w)}',
                                     f'{"=":<{LABEL}}{_bits(result,w)}   = 0x{result:X}'])]
            elif operation=='multiply':
                result,more=self._multiply_steps(a,b);lines += more
            elif operation=='inverse':
                result,table=self._inverse_steps(a)
                lines += [table,f'Check: A × A^(-1) mod p(x) = 0x{self.multiply(a,result):X}']
            elif operation=='divide':
                inv,table=self._inverse_steps(b,'B')
                result,more=self._multiply_steps(a,inv,'A','B⁻¹')
                lines += ['A / B = A × B^(-1) (mod p(x)). First invert B:',table,
                          f'Then multiply A × B^(-1) = 0x{a:X} × 0x{inv:X}:']+more
                lines.append(f'Check: quotient × B = 0x{result:X} × 0x{b:X} = 0x{self.multiply(result,b):X} = A')
            else: raise ValueError('Unrecognized operation')
        lines += [f'Result: {polynomial(result)}',f'Binary: {result:0{max(self.m,result.bit_length())}b}',f'Hexadecimal: 0x{result:X}']
        return result,lines


def parse_input(value,mode):
    s=value.strip().replace(' ','').replace('_','')
    if not s: raise ValueError('Enter a value')
    base={'Binary':2,'Hexadecimal':16}.get(mode)
    if base is None: raise ValueError('Invalid representation')
    try: return int(s,base)
    except ValueError: raise ValueError(f'Invalid {mode.lower()} number: {value!r}') from None
