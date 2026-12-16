# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     A view of physical memory has the caching its protection asks for
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = r'''
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define _In_
#define _Inout_
#define _Inout_opt_
#define FALSE 0
#define NT_SUCCESS(s) ((s) >= 0)
#define PAGE_SIZE 4096ULL
#define PAGE_SHIFT 12
#define MAXULONG 0xffffffffULL
#define PAGE_ALIGN(p) ((void *)((uintptr_t)(p) & ~(PAGE_SIZE - 1)))
#define ROUND_TO_PAGES(n) (((n) + PAGE_SIZE - 1) & ~(PAGE_SIZE - 1))
#define MI_PROT_WITHOUT_CACHE(p) (p)
enum { PAGE_READWRITE = 4, PAGE_NOCACHE = 0x200, PAGE_WRITECOMBINE = 0x400, NonPagedPool = 0 };
enum { MI_LEAF_NOCACHE = 8, MI_LEAF_WRITECOMBINE = 0x10, MI_LEAF_DEVICE = 0x20 };
enum { STATUS_SUCCESS = 0, STATUS_NOT_SUPPORTED = -1, STATUS_INVALID_VIEW_SIZE = -2, STATUS_INSUFFICIENT_RESOURCES = -3 };
typedef void *PVOID;
typedef int32_t NTSTATUS;
typedef uint32_t ULONG;
typedef uint64_t ULONG64, MI_FRAME_NUMBER, *PMI_FRAME_NUMBER;
typedef int64_t LONGLONG;
typedef uintptr_t ULONG_PTR;
typedef size_t SIZE_T, *PSIZE_T;
typedef union { int64_t QuadPart; } *PLARGE_INTEGER, LARGE_INTEGER;
typedef struct { int IsSystem; } MI_ADDRESS_SPACE, *PMI_ADDRESS_SPACE;
static ULONG Flags;
static int MiFrameIsRam(ULONG64 f) { return f < 0x1000; }
static void *ExAllocatePoolWithTag(int t, size_t n, ULONG g) { return malloc(n); }
static void ExFreePoolWithTag(void *p, ULONG g) { free(p); }
static NTSTATUS MiMapFramesUser(PMI_ADDRESS_SPACE s, const MI_FRAME_NUMBER *f, ULONG n, ULONG p, ULONG l, int b, ULONG64 *v) { Flags = l; *v = 0x10000; return 0; }
'''

MAIN = r'''
static int Cases, Failures;
static void Check(const char *Name, ULONG64 Physical, ULONG Protect, ULONG Want)
{
    MI_ADDRESS_SPACE Space = { 0 };
    LARGE_INTEGER Offset = { Physical };
    SIZE_T Size = PAGE_SIZE;
    PVOID Base = NULL;
    Cases++;
    Flags = ~0u;
    if (MiMapPhysicalView(&Space, &Base, &Offset, &Size, 0, Protect) != 0 || Flags != Want) { Failures++; printf("FAIL %s\n", Name); }
}
int main(void)
{
    Check("device memory is uncached by default", 0xE0000000, PAGE_READWRITE, MI_LEAF_DEVICE);
    Check("device memory asked for uncached is uncached", 0xE0000000, PAGE_READWRITE | PAGE_NOCACHE, MI_LEAF_DEVICE);
    Check("device memory can be write-combined", 0xE0000000, PAGE_READWRITE | PAGE_WRITECOMBINE, MI_LEAF_WRITECOMBINE);
    Check("RAM is cached by default", 0x1000, PAGE_READWRITE, 0);
    Check("RAM can be uncached", 0x1000, PAGE_READWRITE | PAGE_NOCACHE, MI_LEAF_NOCACHE);
    Check("RAM can be write-combined", 0x1000, PAGE_READWRITE | PAGE_WRITECOMBINE, MI_LEAF_WRITECOMBINE);
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
text = (options.root / 'ntos/mm/nt/ntsection.c').read_text(errors='replace').replace('\r\n', '\n')
body = re.search(r'(?ms)^static\nNTSTATUS\nMiMapPhysicalView\(.*?^\}\n', text).group(0)
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text('\n'.join([HEADER, body, MAIN]))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-Werror=implicit-function-declaration', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
