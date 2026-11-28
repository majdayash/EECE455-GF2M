import unittest,random
from gf2m import Field,MODULI,poly_divmod,parse_input

class FieldTests(unittest.TestCase):
    def test_aes_example(self):self.assertEqual(Field(8).multiply(0x57,0x83),0xC1)
    def test_aes_inverse(self):self.assertEqual(Field(8).inverse(0x53),0xCA)
    def test_divide_by_zero(self):
        with self.assertRaises(ZeroDivisionError):Field(8).divide(15,0)
        with self.assertRaises(ZeroDivisionError):Field(8).inverse(0)
    def test_invalid_elements(self):
        with self.assertRaises(ValueError):Field(4).add(16,0)
        with self.assertRaises(ValueError):Field(3).multiply(-1,2)
    def test_parse(self):
        self.assertEqual(parse_input('0xFF','Hexadecimal'),255)
        self.assertEqual(parse_input('1010','Binary'),10)
    def test_all_field_elements(self):
        for m in range(2,9):
            f=Field(m)
            for a in range(1,1<<m):
                inv=f.inverse(a)
                self.assertEqual(f.multiply(a,inv),1,(m,a))
                self.assertEqual(f.divide(a,a),1,(m,a))
    def test_properties(self):
        rng=random.Random(455)
        for m in range(2,9):
            f=Field(m)
            for _ in range(150):
                a,b,c=[rng.randrange(1<<m) for i in range(3)]
                self.assertEqual(f.add(a,b),f.subtract(a,b))
                self.assertEqual(f.add(a,a),0)
                self.assertEqual(f.multiply(a,b),f.multiply(b,a))
                self.assertEqual(f.multiply(a,f.add(b,c)),f.add(f.multiply(a,b),f.multiply(a,c)))
                if b:self.assertEqual(f.multiply(f.divide(a,b),b),a)
    def test_polynomial_division(self):
        for m,mod in MODULI.items():
            for v in (0,1,0xAB,0xFFFF):
                q,r=poly_divmod(v,mod)
                self.assertEqual(Field._raw_multiply(q,mod)^r,v)
                self.assertLess(r.bit_length(),mod.bit_length())


# ---- Exhaustive check against an independent reference implementation ----
# The reference is written straight from the assignment's polynomial list and
# shares no code with gf2m.py: shift-and-reduce multiplication, bit-by-bit
# (Horner) reduction, and brute-force table search for inverses and quotients.
ASSIGNMENT_EXPONENTS={2:(2,1,0),3:(3,2,0),4:(4,3,0),5:(5,2,0),6:(6,1,0),7:(7,1,0),8:(8,4,3,1,0)}

def ref_modulus(m): return sum(1<<e for e in ASSIGNMENT_EXPONENTS[m])

def ref_multiply(a,b,m):
    """Shift-and-add with reduction after every shift (the 'xtime' method)."""
    p=ref_modulus(m);r=0
    for _ in range(m):
        if b&1:r^=a
        b>>=1;a<<=1
        if a>>m&1:a^=p
    return r

def ref_reduce(v,m):
    """Feed bits in from the top (Horner), cancelling x^m as soon as it appears."""
    p=ref_modulus(m);r=0
    for i in range(v.bit_length()-1,-1,-1):
        r=(r<<1)|(v>>i&1)
        if r>>m&1:r^=p
    return r

class ExhaustiveReferenceTests(unittest.TestCase):
    def test_moduli_match_assignment(self):
        for m in range(2,9):self.assertEqual(MODULI[m],ref_modulus(m),m)
    def test_every_operand_pair(self):
        """All (a,b) in all 7 fields: +, -, x, / and every inverse (87,376 pairs)."""
        for m in range(2,9):
            f=Field(m);n=1<<m
            table=[[ref_multiply(a,b,m) for b in range(n)] for a in range(n)]
            ref_inv={a:next(b for b in range(1,n) if table[a][b]==1) for a in range(1,n)}
            for a in range(n):
                if a:
                    self.assertEqual(f.inverse(a),ref_inv[a],(m,a))
                    self.assertEqual(sum(table[a][b]==1 for b in range(n)),1,(m,a))  # inverse is unique
                for b in range(n):
                    self.assertEqual(f.add(a,b),a^b,(m,a,b))
                    self.assertEqual(f.subtract(a,b),a^b,(m,a,b))
                    self.assertEqual(f.multiply(a,b),table[a][b],(m,a,b))
                    if b:
                        q=f.divide(a,b)
                        self.assertEqual(table[q][b],a,(m,a,b))
                        self.assertEqual(sum(table[x][b]==a for x in range(n)),1,(m,a,b))  # quotient is unique
                    else:
                        with self.assertRaises(ZeroDivisionError):f.divide(a,b)
    def test_reduction(self):
        rng=random.Random(632)
        for m in range(2,9):
            f=Field(m)
            for v in range(1<<12):self.assertEqual(f.reduce(v),ref_reduce(v,m),(m,v))
            for _ in range(500):
                v=rng.getrandbits(200);self.assertEqual(f.reduce(v),ref_reduce(v,m),(m,v))

class ExplanationTests(unittest.TestCase):
    """steps() must return the same answer as the direct functions, and its
    worked traces must end on that answer."""
    def test_steps_agree_with_operations(self):
        ops={'add':Field.add,'subtract':Field.subtract,'multiply':Field.multiply,'divide':Field.divide}
        for m in range(2,6):
            f=Field(m);n=1<<m
            for a in range(n):
                if a:self.assertEqual(f.steps('inverse',a)[0],f.inverse(a))
                self.assertEqual(f.steps('reduce',a*n+a)[0],f.reduce(a*n+a))
                for b in range(n):
                    for name,fn in ops.items():
                        if name=='divide' and b==0:continue
                        self.assertEqual(f.steps(name,a,b)[0],fn(f,a,b),(m,name,a,b))
    def test_traces_show_aes_examples(self):
        f=Field(8)
        text='\n'.join(f.steps('multiply',0x57,0x83)[1])
        self.assertIn('10101101111001',text)            # carry-less product 0x2B79
        self.assertIn('00000011000001   = 0xC1',text)   # end of the reduction
        text='\n'.join(f.steps('inverse',0x53)[1])
        for row in ('x² + 1','x⁴ + x²','0x45','0xCA'):self.assertIn(row,text)  # Euclid table rows
    def test_step_errors(self):
        f=Field(8)
        with self.assertRaises(ZeroDivisionError):f.steps('divide',0x57,0)
        with self.assertRaises(ZeroDivisionError):f.steps('inverse',0)
        with self.assertRaises(ValueError):f.steps('multiply',0x100,1)
        with self.assertRaises(ValueError):f.steps('reduce',-1)

if __name__=='__main__':unittest.main()
