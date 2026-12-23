#!/usr/bin/env python3
"""ff1_direct_to_hook.py <ff1vita root> ADDR...: point the generated code's direct calls __imp__sub_ADDR(ctx, base) at
the hook sub_ADDR(ctx, base) (for hooks added after codegen: direct_calls.py made calls of unhooked functions direct).
Idempotent. Re-run after every codegen."""
import sys, glob, re
root, addrs = sys.argv[1], sys.argv[2:]
for a in addrs:
    n = 0
    for f in glob.glob(f'{root}/app/generated/default/feedingfrenzy_recomp.*.cpp') + glob.glob(f'{root}/app/generated/hot/*.h'):
        s = open(f).read()
        t = re.sub(r'(?<![\w])__imp__sub_%s\(ctx, base\);' % a, 'sub_%s(ctx, base);' % a, s)
        # the function's own definition stays
        if t != s:
            n += s.count('__imp__sub_%s(ctx, base);' % a) - t.count('__imp__sub_%s(ctx, base);' % a)
            open(f, 'w').write(t)
    print(a, n, 'call sites pointed at the hook')
