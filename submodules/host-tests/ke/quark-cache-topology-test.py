# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     The Quark SoC X1000 reports its L1 cache although CPUID does not describe it
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
import pathlib
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--root', required=True, type=pathlib.Path)
parser.add_argument('--cc', required=True)
args = parser.parse_args()
source = (args.root / 'ntos/ke/procinfo.c').read_text()
start = source.index('static\nULONG\nKipCeilLog2(')
end = source.index('static\nVOID\nKipSampleActiveProcessors(')
functions = source[start:end]

fixture = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define VOID void
#define _In_
#define _Out_
#define _Inout_
#define _Out_writes_all_(x)
#define TRUE 1
#define FALSE 0
#define ASSERT assert
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define RtlZeroMemory(d, l) memset((d), 0, (l))
typedef unsigned char UCHAR, BOOLEAN;
typedef unsigned short USHORT;
typedef unsigned int ULONG;
typedef enum { CacheUnified, CacheInstruction, CacheData, CacheTrace } PROCESSOR_CACHE_TYPE;
typedef struct { UCHAR Level; UCHAR Associativity; USHORT LineSize; ULONG Size; PROCESSOR_CACHE_TYPE Type; } CACHE_DESCRIPTOR;
static int RtlFindMostSignificantBit(unsigned long long Value) { return 63 - __builtin_clzll(Value); }

static ULONG MaxLeaf;
static void KipCpuId(ULONG Leaf, ULONG SubLeaf, ULONG Regs[4])
{
    (void)SubLeaf;
    memset(Regs, 0, 4 * sizeof(ULONG));
    if (Leaf == 0)
    {
        Regs[0] = MaxLeaf;
        Regs[1] = 0x756E6547;
        Regs[3] = 0x49656E69;
        Regs[2] = 0x6C65746E;
    }
    else if (Leaf == 1 && MaxLeaf >= 1)
    {
        Regs[0] = 0x590;
        Regs[3] = 0x07808141;
    }
    else if (Leaf == 2 && MaxLeaf >= 2)
    {
        Regs[0] = 0x00000001;
    }
    else if (Leaf == 0x80000000)
    {
        Regs[0] = 0x80000008;
    }
}
@FUNCTIONS@
int main(void)
{
    static const ULONG Leaves[] = { 2, 7 };
    for (unsigned i = 0; i < sizeof(Leaves) / sizeof(Leaves[0]); i++)
    {
        KIP_CPU_SAMPLE Sample;
        MaxLeaf = Leaves[i];
        KipSampleCurrentProcessor(&Sample);
        if (Sample.CacheCount != 1)
        {
            printf("FAIL max leaf %u: %u cache records, expected 1\n", MaxLeaf, Sample.CacheCount);
            return 1;
        }
        assert(Sample.Valid);
        assert(Sample.Cache[0].Descriptor.Level == 1);
        assert(Sample.Cache[0].Descriptor.Type == CacheUnified);
        assert(Sample.Cache[0].Descriptor.Size == 16 * 1024);
        assert(Sample.Cache[0].Descriptor.LineSize == 16);
        assert(Sample.Cache[0].Descriptor.Associativity == 4);
        assert(Sample.Cache[0].ShareShift == 0);
    }
    printf("quark-cache-topology: L1 cache reported\n");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as directory:
    path = pathlib.Path(directory)
    (path / 'quark.c').write_text(fixture.replace('@FUNCTIONS@', functions))
    subprocess.run([args.cc, '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                    str(path / 'quark.c'), '-o', str(path / 'quark')], check=True)
    subprocess.run([str(path / 'quark')], check=True)
