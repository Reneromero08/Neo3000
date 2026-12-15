.file "entry.S"
.section .multiboot
.align 4
.long 0x1BADB002
.long 1
.long -(0x1BADB002 + 1)
.section .text
.global _start
_start:
    mov $stack_top, %esp
    sub $8, %esp
    push %ebx
    push %eax
    call neo_main
1:  hlt
    jmp 1b
.section .bss
.align 16
    .skip 32768
stack_top:
.section .note.GNU-stack,"",@progbits
