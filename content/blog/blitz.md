+++
title = "Blitz, an x86-64 compiler backend in Rust"
description = "What Blitz is, how to generate machine code with it from Rust, and what happens inside."
date = 2026-12-22
[taxonomies]
categories = ["rust", "compilers", "x86_64"]
[extra]
series = "Blitz"
series_part = 1
+++

[Blitz](https://github.com/edg-l/blitz) is a compiler backend I'm writing in Rust, you describe functions with a Rust API and it gives you an object file with optimized x86-64 machine code.

If you are making a programming language, the backend is the part that comes after parsing and type checking. Most people use [LLVM](https://llvm.org/) for it, which is really good but also a huge C++ project that you have to install and link to.

Blitz doesn't use LLVM. It has 3 direct dependencies ([`smallvec`](https://docs.rs/smallvec), [`tracing`](https://docs.rs/tracing) and [`tracing-subscriber`](https://docs.rs/tracing-subscriber)), everything else is in the repo: the optimizer, the register allocator, the instruction encoder and the code that writes the [ELF](https://en.wikipedia.org/wiki/Executable_and_Linkable_Format) file.

For now it only targets x86-64 Linux, I also plan to support x86-64 Windows.

I started it for fun, I wanted to see how fast the generated code can get when the compiler only has to care about x86-64.

## Using it

```sh
cargo add blitzgen
```

This post uses version `0.2.0`.

Here is a function that adds 2 numbers:

```rust
use blitzgen::compile::{CompileOptions, compile};
use blitzgen::ir::builder::FunctionBuilder;
use blitzgen::ir::types::Type;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    // fn add(a: i64, b: i64) -> i64 { a + b }
    let mut b = FunctionBuilder::new("add", &[Type::I64, Type::I64], &[Type::I64]);
    let p = b.params().to_vec();
    let sum = b.add(p[0], p[1]);
    b.ret(Some(sum));

    let obj = compile(b.finalize()?, &CompileOptions::default(), None)?;
    obj.write_to(std::path::Path::new("add.o"))?;
    Ok(())
}
```

The object file is like any other, you can call the function from C:

```c
#include <stdio.h>

long add(long a, long b);

int main(void) { printf("%ld\n", add(40, 2)); }
```

```console
$ cargo run
$ cc main.c add.o -o demo && ./demo
42
```

If you make a mistake, `finalize` returns an error that tells you which block is wrong:

```
block 1 expects 2 arguments, got 1
```

## Variables and loops

The [intermediate representation](https://en.wikipedia.org/wiki/Intermediate_representation) (IR) is in [SSA form](https://en.wikipedia.org/wiki/Static_single-assignment_form), each value is assigned once and never changes.

That's nice for the optimizer but annoying when your language has variables, so the builder can do the conversion for you. You declare a variable, then write and read it with `def_var` and `use_var`.

This adds the squares of the numbers below `n`:

```rust
let mut b = FunctionBuilder::new("squares", &[Type::I64], &[Type::I64]);
let n = b.params()[0];

let i = b.declare_var(Type::I64);
let total = b.declare_var(Type::I64);
let zero = b.const_i64(0);
b.def_var(i, zero);
b.def_var(total, zero);

let header = b.create_block();
let body = b.create_block();
let exit = b.create_block();
b.jump(header, &[]);

// while i < n
b.set_block(header);
let i_now = b.use_var(i);
let more = b.icmp(CondCode::Slt, i_now, n);
b.branch(more, body, exit, &[], &[]);
b.seal_block(body);
b.seal_block(exit);

// total += i * i; i += 1;
b.set_block(body);
let i_now = b.use_var(i);
let square = b.mul(i_now, i_now);
let total_now = b.use_var(total);
let sum = b.add(total_now, square);
b.def_var(total, sum);
let one = b.const_i64(1);
let next = b.add(i_now, one);
b.def_var(i, next);
b.jump(header, &[]);
b.seal_block(header); // nothing else jumps to the header

b.set_block(exit);
let result = b.use_var(total);
b.ret(Some(result));
```

Sealing a block means that you already added all the jumps to it. If you have used [`cranelift-frontend`](https://docs.rs/cranelift-frontend) this will look familiar.

The [`language` example](https://github.com/edg-l/blitz/blob/v0.2.0/examples/language.rs) is a small language with functions, `while` and `if`, from source text to machine code in about 320 lines.

## What happens inside

After you call `compile`, the function goes through these steps:

- **Optimization**: inlining, constant propagation, moving code out of loops, [vectorization](https://en.wikipedia.org/wiki/Automatic_vectorization) with SSE2 and [others](https://github.com/edg-l/blitz/blob/v0.2.0/docs/LAYOUT.md#pipeline).
- **Instruction selection**: turning a generic "add" or "multiply" into real x86 instructions.
- **Register allocation**: fitting all the values in the few registers x86-64 has, with [graph coloring](https://en.wikipedia.org/wiki/Register_allocation#Graph-coloring_allocation).
- **Emission**: ordering the blocks, encoding the instructions and writing the ELF file.

## The e-graph

There is usually more than one way to compute something in x86. To multiply by 5 you can use `imul`, or a shift and an addition, or a single [`lea`](https://www.felixcloutier.com/x86/lea), an instruction made to compute addresses that is also good for this.

Blitz keeps all the options in an [e-graph](https://en.wikipedia.org/wiki/E-graph), a data structure that groups expressions that compute the same value.

{{ egraph_mul5() }}

At first there is only the `mul`, which is what the program asked for. The others come from rewrite rules, small Rust functions that look at one node and return other ways to compute the same value.

Two of them are used here:

```
a * 5         =  a + (a << 2)    // multiplying by 3, 5 or 9 is a shift and an add
a + (a << 2)  =  a + a*4         // a shift by 1, 2 or 3 fits in an x86 address
```

The second rule works on the `add` that the first one made. Nothing gets replaced, each result is added to the same group as the original.

Then it has to pick one. Each instruction has a cost, which is its [latency plus its reciprocal throughput](https://www.agner.org/optimize/instruction_tables.pdf) and a bit more for each byte it takes.

Blitz starts from the inputs and goes up. The total of a node is its own cost plus the cheapest way to compute what it reads, and each group keeps only its cheapest node:

{{ egraph_cost() }}

The `mul` at the top is generic, it means "multiply these two values" without saying which instruction does it. It's what you get when you call `b.mul()`, and what most rules look for, that way they don't need to know every form of `imul`.

But the CPU can't run it, that's why its cost is infinite. It can never be picked, one of the real instructions has to be.

The cheapest one is `addr`, the address `a + a*4`. x86 can compute it for free as part of a load or store, and when there is none, like here, it becomes a `lea`:

```asm
lea    rax, [rdi+rdi*4]
ret
```

If you want to see this for your own code, `BLITZ_DEBUG=egraph` prints all the groups with their costs and what was picked.

Keeping all the options matters because the best choice for one piece can be a bad one for the whole.

Take `i * 8`. When it's all you need, the cheapest way is a shift:

```asm
shl    rdi, 0x3
```

But it also shows up when you read `p[i]` from an array of 8 byte values, because the address is `p + i * 8`. An x86 load can do that multiplication by itself:

{{ address_choice() }}

If Blitz decided on the shift as soon as it saw `i * 8`, the load would need an extra instruction before it. The group still has all the forms, so the rule for addresses can see that it's a multiplication by 8 and use it:

```asm
mov    rax, QWORD PTR [rdi+rsi*8]
```

The shift is still in the e-graph, it just isn't part of the cheapest result.

Other compilers get this right too. [LLVM](https://llvm.org/docs/CodeGenerator.html#instruction-selection) does it in a separate pass after optimizing, in Blitz it comes from the same rules and costs as everything else.

E-graphs usually come together with [equality saturation](https://egraphs-good.github.io/), which means applying the rules again and again until they find nothing new. Blitz `0.1.0` did that, but it was worth 0.39% of the instructions in the test programs, so now each rule is applied once when a node is created.

## The generated code

This loop is a simple checksum:

```c
for (long i = 0; i < n; i++) {
    a = (a + p[i]) & 0xffff;
    b = (b + a) & 0xffff;
}
```

And this is what Blitz makes of it:

```asm
loop:
    movzx  rax, BYTE PTR [rdi+rcx*1]
    add    r8d, eax
    add    edx, r8d
    lea    rcx, [rcx+0x1]
    cmp    rcx, rsi
    jl     loop
```

There is no `& 0xffff` in the loop. The low 16 bits of a sum only depend on the low 16 bits of its inputs, so it's enough to mask both totals once at the end.

That makes this loop about twice as fast, but don't take it as the general case.

On the 24 small loops I use to measure, Blitz is about level with `gcc -O2` and takes 28% more cycles than `clang -O2`. They were all written for this project, your code may give other results. The [README](https://github.com/edg-l/blitz/tree/v0.2.0#how-fast-is-the-generated-code) has the full table.

## Testing it

The worst thing a compiler can do is generate wrong code without telling you.

The repo has a small C compiler, [`tinyc`](https://github.com/edg-l/blitz/tree/v0.2.0/crates/tinyc), that exists to test Blitz. Each test program is compiled without optimizations, with them, and with the C compiler of the system, and all 3 have to give the same result.

There are also [generators](https://github.com/edg-l/blitz/tree/v0.2.0/tests/fuzz) that write random programs with a known output.

The unoptimized mode has its own register allocator, a really simple one that keeps everything on the stack. If both modes shared the same one, a bug in it could give the same wrong result in both and the comparison would not see it.

## What is missing

Blitz is young and I wouldn't use it in production yet. It has no debug info, no unwinding, no position independent code and no atomics.

If you need a backend for something serious, [Cranelift](https://cranelift.dev/) is also written in Rust, it's mature and it supports more architectures.

But if you want to play with making a language, or read how a backend works without going through LLVM, you can start with the [examples](https://github.com/edg-l/blitz/tree/v0.2.0/examples) and the [IR guide](https://github.com/edg-l/blitz/blob/v0.2.0/docs/ir.md).
