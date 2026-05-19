class StackVM:
    def __init__(self, program, initial_stack):
        self.program = program
        self.stack = list(initial_stack)
        self.call_stack = []
        self.pc = 0
        
    def execute(self):
        steps = 0
        while self.pc < len(self.program) and steps < 1000:
            inst, *args = self.program[self.pc]
            if inst == 'PUSH':
                self.stack.append(args[0])
            elif inst == 'POP':
                self.stack.pop()
            elif inst == 'ADD':
                b = self.stack.pop()
                a = self.stack.pop()
                self.stack.append(a + b)
            elif inst == 'SUB':
                b = self.stack.pop()
                a = self.stack.pop()
                self.stack.append(a - b)
            elif inst == 'DUP':
                self.stack.append(self.stack[-1])
            elif inst == 'SWAP':
                self.stack[-1], self.stack[-2] = self.stack[-2], self.stack[-1]
            elif inst == 'JNZ':
                val = self.stack.pop()
                if val != 0:
                    self.pc = args[0]
                    continue
            elif inst == 'CALL':
                self.call_stack.append(self.pc + 1)
                self.pc = args[0]
                continue
            elif inst == 'RET':
                self.pc = self.call_stack.pop()
                continue
            elif inst == 'JMP':
                self.pc = args[0]
                continue
            self.pc += 1
            steps += 1
        return self.stack

program = [
    ('CALL', 3),
    ('JMP', 15),
    ('JMP', 15),
    ('DUP',),
    ('PUSH', 1),
    ('SUB',),
    ('JNZ', 9),
    ('RET',),
    ('RET',),
    ('DUP',),
    ('PUSH', 1),
    ('SUB',),
    ('CALL', 3),
    ('ADD',),
    ('RET',)
]
vm = StackVM(program, [6])
print(vm.execute())