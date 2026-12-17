#!/usr/bin/env python3
"""Offline codegen for the OP195 exact catalytic MLP projection."""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import build

LOOP = HERE.parent / 'loop'


def check(ok, why):
    if not ok:
        raise AssertionError(why)


def replace_once(text, old, new, why):
    count = text.count(old)
    check(count == 1, f'{why}: expected one match, got {count}')
    return text.replace(old, new, 1)


def extract_project_n(word):
    signature = 'static uint32_t project_n(const uint16_t *x,const uint16_t *w,unsigned width)'
    check(word.count(signature) == 1, 'project_n definition')
    start = word.index(signature)
    brace = word.index('{', start)
    check(not word[start + len(signature):brace].strip(), 'project_n signature tail')
    depth = 0
    for pos in range(brace, len(word)):
        ch = word[pos]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return word[start:pos + 1]
    raise AssertionError('unbalanced project_n')


def make_cat_project(word):
    block = extract_project_n(word)
    block = replace_once(
        block,
        'static uint32_t project_n(const uint16_t *x,const uint16_t *w,unsigned width)',
        'static F cat_project(const B *x,const B *w,unsigned width)',
        'cat_project signature')

    old_prod = 'unsigned prod=((ea?128:0)+(a&127))*((eb?128:0)+(b&127));'
    new_prod = '''uint32_t a_sig=(ea?128:0)+(a&127);
        uint32_t b_sig=(eb?128:0)+(b&127);
        unsigned prod;
        if (cat_mode==1) {
            prod=a_sig*b_sig;
        } else {
            volatile uint32_t old=loan[i];
            unsigned flip=cat_mode==3 && !cat_fired && a_sig && b_sig;
            unsigned omit=cat_mode==2 && !cat_fired && a_sig && b_sig;
            loan[i]+=a_sig;
            if (flip) {
                loan[i]^=128U;
                cat_fired=1;
            }
            prod=loan[i]*b_sig-old*b_sig;
            if (flip) loan[i]^=128U;
            if (omit) {
                cat_fired=1;
            } else {
                loan[i]-=a_sig;
            }
            if (loan[i]!=old) {
                cat_error=1;
                numeric_error=1;
                loan[i]=old;
                return invalid();
            }
            ++cat_count;
        }'''
    check(block.count(old_prod) == 1, 'project_n prod line')
    return block.replace(old_prod, new_prod, 1)


def main(argv):
    if len(argv) != 2:
        raise SystemExit('usage: python3 -IB exact.py OUT')
    out = Path(argv[1])
    check(out.is_dir(), 'OUT must be an existing directory')

    build.headers(out)

    word = (out / 'word_n.h').read_text(encoding='utf-8')
    cat_project = make_cat_project(word)

    loop_text = (LOOP / 'model.h').read_text(encoding='utf-8')
    math32 = str((HERE.parent / 'block' / 'math32.h').resolve())
    loop_text = replace_once(
        loop_text,
        '#include "../block/math32.h"',
        '#include "' + math32 + '"',
        'math32 include')

    anchor = 'static volatile F *loan;\n'
    definitions = (
        'static unsigned cat_mode; /* 0 catalytic, 1 plain, 2 omit inverse, 3 flip */\n'
        'static unsigned cat_fired, cat_error;\n'
        'static uint64_t cat_count;\n'
        + cat_project + '\n')
    loop_text = replace_once(loop_text, anchor, anchor + definitions, 'loan anchor')
    loop_text = replace_once(
        loop_text,
        'project_n(hidden,down[i],FF)',
        'cat_project(hidden,down[i],FF)',
        'down projection')

    attention_text = (LOOP / 'attention.h').read_text(encoding='utf-8')
    (out / 'attention.h').write_text(attention_text, encoding='utf-8')
    (out / 'model.h').write_text(loop_text, encoding='utf-8')
    shutil.copyfile(LOOP / 'loop.h', out / 'loop.h')


if __name__ == '__main__':
    main(sys.argv)
