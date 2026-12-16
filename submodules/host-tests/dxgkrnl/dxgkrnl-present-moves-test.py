#!/usr/bin/env python3
# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     A present with moves reaches the miniport without extra damage, and a move that cannot be passed on becomes damage
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--root', required=True)
parser.add_argument('--cc', required=True)
args = parser.parse_args()
root = pathlib.Path(args.root) / 'drivers/directx/dxgkrnl'
display = (root / 'display.c').read_text()


def extract(name, required=True):
    match = re.search(r'(?ms)^static[ \t]+\w+[ \t]*\n' + name + r'\([^;{]*?\)\n\{\n.*?^\}\n', display)
    if not match:
        if required:
            raise RuntimeError(name + ' not found')
        return ''
    return match.group(0) + '\n'


fixture = r'''
#include <stdio.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef unsigned char UCHAR, BOOLEAN;
typedef unsigned int ULONG, UINT;
typedef int LONG, NTSTATUS, KPROCESSOR_MODE;
typedef long long LONG64, LONGLONG;
typedef unsigned long long ULONG64, ULONGLONG;
typedef size_t SIZE_T;
typedef uintptr_t ULONG_PTR;
typedef void VOID, *PVOID;
typedef const char *PCSTR;
typedef ULONG D3DDDI_VIDEO_PRESENT_SOURCE_ID;
#define TRUE 1
#define FALSE 0
#define _In_
#define _Out_
#define _In_opt_
#define _Inout_
#define _In_reads_opt_(x)
#define _Inout_updates_(x)
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define KernelMode 0
#define UserMode 1
#define FIELD_OFFSET(t, f) offsetof(t, f)
#define RtlZeroMemory(p, n) memset((p), 0, (n))
#define STATUS_SUCCESS ((NTSTATUS)0)
#define STATUS_UNSUCCESSFUL ((NTSTATUS)0xC0000001)
#define STATUS_INVALID_PARAMETER ((NTSTATUS)0xC000000D)
#define STATUS_ACCESS_DENIED ((NTSTATUS)0xC0000022)
#define STATUS_BUFFER_TOO_SMALL ((NTSTATUS)0xC0000023)
#define STATUS_NOT_SUPPORTED ((NTSTATUS)0xC00000BB)
#define STATUS_INVALID_BUFFER_SIZE ((NTSTATUS)0xC0000206)
#define STATUS_GRAPHICS_VIDPN_SOURCE_IN_USE ((NTSTATUS)0xC01E0342)
#define NT_SUCCESS(s) ((NTSTATUS)(s) >= 0)
#define DXGK_PRESENT_TRACE_LOG_LIMIT 32
#define DXGK_PRESENT_TRACE_SLOW_US 20000ULL
#define DXGK_DIRTY_RECT_SLOTS 64U
#define DXGK_PRESENT_DIRTY_MAX_RECTS 64u
#define DXGK_PRESENT_DIRTY_FLUSH 4u
#define DWM_PRESENT_MAX_MOVES 8u
static int Failures, Cases;
#define ASSERT(x) do { if (!(x)) { printf("assertion failed: %s\n", #x); Failures++; } } while (0)
typedef struct { LONG left, top, right, bottom; } RECT, RECTL;
typedef struct { LONG x, y; } POINTL;
typedef struct { POINTL SourcePoint; RECTL DestRect; } DWM_MOVE_RECT;
typedef struct { POINTL SourcePoint; RECT DestRect; } D3DKMT_MOVE_RECT;
typedef struct
{
    ULONG StructSize, Flags, RectCount, SourcePitch, SourceSize;
    ULONG_PTR Source;
    ULONG MoveCount;
    DWM_MOVE_RECT Moves[DWM_PRESENT_MAX_MOVES];
    RECTL Rects[1];
} DXGK_PRESENT_DIRTY_RECTS_INPUT, *PDXGK_PRESENT_DIRTY_RECTS_INPUT;
typedef struct { BOOLEAN UseDodLayout; BOOLEAN IsDisplayOnlyDriver; } MINIPORT_CONTEXT;
typedef struct { MINIPORT_CONTEXT *MiniportContext; } DXGKRNL_ADAPTER, *PDXGKRNL_ADAPTER;
typedef struct
{
    PVOID ShadowFb;
    ULONG ShadowFbPitch, ShadowFbSize, CommittedWidth, CommittedHeight;
    BOOLEAN VidPnCommitted, HeadlessDesktop;
} DXGKRNL_SHARED_SURFACE_SNAPSHOT, *PDXGKRNL_SHARED_SURFACE_SNAPSHOT;
typedef struct
{
    D3DDDI_VIDEO_PRESENT_SOURCE_ID VidPnSourceId;
    PVOID pSource;
    ULONG BytesPerPixel;
    LONG Pitch;
    struct { ULONG Value; } Flags;
    ULONG NumMoves;
    D3DKMT_MOVE_RECT *pMoves;
    ULONG NumDirtyRects;
    RECT *pDirtyRect;
    PVOID pfnPresentDisplayOnlyProgress;
} DXGKARG_PRESENT_DISPLAYONLY;

#define W 64
#define H 48
static ULONG Pixels[H][W], Front[H][W], Back[H][W];
static const PVOID MmSystemRangeStart = (PVOID)0x1000;
enum { PathMiniport, PathSharedPrimary, PathGop } static Path;
static ULONG Presents, MovesSeen, DirtyPixels;
static LONG g_PresentCallCount, g_ScanoutCopyCount, g_PresentShadowTraceCount;
static LONG64 g_PresentCallTotalUs, g_PresentCallMaxUs;
#define DXGKRNL_TRACE(...) ((void)0)
static LONG InterlockedIncrement(LONG *v) { return ++*v; }
static LONG64 InterlockedAdd64(LONG64 *v, LONG64 a) { return *v += a; }
static void DxgkpUpdateMaximum64(LONG64 *v, ULONGLONG n) { if ((LONG64)n > *v) *v = (LONG64)n; }
static ULONGLONG DxgkpDisplayTraceNow100ns(void) { return 0; }
static ULONGLONG DxgkpDisplayTraceElapsedUs(ULONGLONG s) { return s; }
static BOOLEAN DxgkpBootLogHoldsDisplay(void) { return FALSE; }
static NTSTATUS DxgkpAcquireSharedSurfaceSnapshot(PDXGKRNL_ADAPTER a, PDXGKRNL_SHARED_SURFACE_SNAPSHOT s)
{
    (void)a;
    *s = (DXGKRNL_SHARED_SURFACE_SNAPSHOT){ Pixels, W * 4, sizeof(Pixels), W, H, TRUE, FALSE };
    return STATUS_SUCCESS;
}
static void DxgkpReleaseSharedSurfaceSnapshot(PDXGKRNL_SHARED_SURFACE_SNAPSHOT s) { (void)s; }
static void CopyDirty(const RECT *r)
{
    LONG x, y;
    ASSERT(r->left >= 0 && r->top >= 0 && r->right <= W && r->bottom <= H && r->left < r->right && r->top < r->bottom);
    for (y = r->top; y < r->bottom; y++)
        for (x = r->left; x < r->right; x++, DirtyPixels++)
            Front[y][x] = Pixels[y][x];
}
static void Apply(const DXGKARG_PRESENT_DISPLAYONLY *p)
{
    LONG x, y;
    ULONG i;
    Presents++;
    ASSERT(p->NumMoves != 0 || p->NumDirtyRects != 0);
    ASSERT((p->NumMoves != 0) == (p->pMoves != NULL));
    ASSERT(p->NumDirtyRects <= DXGK_DIRTY_RECT_SLOTS);
    for (i = 0; i < p->NumMoves; i++, MovesSeen++)
    {
        const D3DKMT_MOVE_RECT *m = &p->pMoves[i];
        memcpy(Back, Front, sizeof(Back));
        for (y = m->DestRect.top; y < m->DestRect.bottom; y++)
            for (x = m->DestRect.left; x < m->DestRect.right; x++)
                Front[y][x] = Back[m->SourcePoint.y + y - m->DestRect.top][m->SourcePoint.x + x - m->DestRect.left];
    }
    for (i = 0; i < p->NumDirtyRects; i++)
        CopyDirty(&p->pDirtyRect[i]);
}
static NTSTATUS DxgkpCallMiniportShadowPresent(PDXGKRNL_ADAPTER a, DXGKARG_PRESENT_DISPLAYONLY *p, BOOLEAN *h)
{
    (void)a;
    *h = Path == PathMiniport;
    if (Path != PathMiniport)
        return STATUS_NOT_SUPPORTED;
    Apply(p);
    return STATUS_SUCCESS;
}
static NTSTATUS DxgkpPresentDisplayOnlyToSharedPrimary(PDXGKRNL_ADAPTER a, PDXGKRNL_SHARED_SURFACE_SNAPSHOT s, DXGKARG_PRESENT_DISPLAYONLY *p, ULONG64 g)
{
    (void)a; (void)s; (void)g;
    if (Path != PathSharedPrimary)
        return STATUS_NOT_SUPPORTED;
    ASSERT(p->NumMoves == 0);
    ASSERT(p->NumDirtyRects != 0);
    Apply(p);
    return STATUS_SUCCESS;
}
static ULONG64 DxgkVidPnGetCompositorGeneration(PDXGKRNL_ADAPTER a, D3DDDI_VIDEO_PRESENT_SOURCE_ID id) { (void)a; (void)id; return 0; }
static NTSTATUS DxgkpBlitShadowToGop(PDXGKRNL_ADAPTER a, PDXGKRNL_SHARED_SURFACE_SNAPSHOT s, RECT *r) { (void)a; (void)s; CopyDirty(r); return STATUS_SUCCESS; }
static BOOLEAN DxgkPostDisplayCoreFirmwareScanout(BOOLEAN DisplayOnlyDriver, BOOLEAN VidPnCommitted) { return DisplayOnlyDriver || !VidPnCommitted; }
static void DxgkPresentAccountFrame(PDXGKRNL_ADAPTER a, ULONG id) { (void)a; (void)id; }
'''

harness = r'''
static void Draw(const DWM_MOVE_RECT *m)
{
    static ULONG Old[H][W];
    LONG x, y, dx = m->SourcePoint.x - m->DestRect.left, dy = m->SourcePoint.y - m->DestRect.top;
    memcpy(Old, Pixels, sizeof(Old));
    for (y = max(m->DestRect.top, 0); y < min(m->DestRect.bottom, H); y++)
        for (x = max(m->DestRect.left, 0); x < min(m->DestRect.right, W); x++)
            Pixels[y][x] = x + dx >= 0 && x + dx < W && y + dy >= 0 && y + dy < H ? Old[y + dy][x + dx] : 0xABCDEF;
}

static void Test(const char *Name, int TestPath, BOOLEAN Dod, const RECTL *Rects, ULONG Count, const DWM_MOVE_RECT *Moves, ULONG MoveCount,
                 ULONG ExpectedMoves, ULONG ExpectedDirty)
{
    MINIPORT_CONTEXT Miniport = { Dod, TRUE };
    DXGKRNL_ADAPTER Adapter = { &Miniport };
    NTSTATUS Status;
    ULONG i;
    LONG x, y;

    Cases++;
    Path = TestPath;
    Presents = MovesSeen = DirtyPixels = 0;
    for (i = 0; i < W * H; i++)
        (&Pixels[0][0])[i] = (&Front[0][0])[i] = i * 2654435761u;
    for (i = 0; i < MoveCount; i++)
        Draw(&Moves[i]);
    for (i = 0; i < Count; i++)
        for (y = max(Rects[i].top, 0); y < min(Rects[i].bottom, H); y++)
            for (x = max(Rects[i].left, 0); x < min(Rects[i].right, W); x++)
                Pixels[y][x] ^= 0x123456;
    Status = DxgkpPresentSourceRects(&Adapter, 0, NULL, 0, 0, Rects, Count, Moves, MoveCount, 0, "test");
    if (Status != STATUS_SUCCESS || memcmp(Front, Pixels, sizeof(Front)) != 0 || MovesSeen != ExpectedMoves || DirtyPixels != ExpectedDirty)
    {
        printf("FAIL %s: status 0x%08x screen %s moves %u (expected %u) dirty %u (expected %u)\n", Name, (unsigned)Status,
               memcmp(Front, Pixels, sizeof(Front)) ? "wrong" : "right", MovesSeen, ExpectedMoves, DirtyPixels, ExpectedDirty);
        Failures++;
    }
}

static void Validate(const char *Name, ULONG Flags, ULONG RectCount, ULONG MoveCount, NTSTATUS Expected)
{
    DXGK_PRESENT_DIRTY_RECTS_INPUT Input;
    NTSTATUS Status;

    Cases++;
    memset(&Input, 0, sizeof(Input));
    Input.StructSize = (ULONG)(FIELD_OFFSET(DXGK_PRESENT_DIRTY_RECTS_INPUT, Rects) + RectCount * sizeof(RECTL));
    Input.Flags = Flags;
    Input.RectCount = RectCount;
    Input.MoveCount = MoveCount;
    Input.Source = (ULONG_PTR)Pixels;
    Input.SourcePitch = W * 4;
    Input.SourceSize = sizeof(Pixels);
    Status = DxgkpSourceDisplayCheckDirtyRects(KernelMode, &Input, Input.StructSize);
    if (Status != Expected)
    {
        printf("FAIL %s: status 0x%08x expected 0x%08x\n", Name, (unsigned)Status, (unsigned)Expected);
        Failures++;
    }
}

int main(void)
{
    static const DWM_MOVE_RECT Up = { { 0, 8 }, { 0, 0, 64, 40 } };
    static const DWM_MOVE_RECT Off = { { 0, 8 }, { 0, -8, 64, 8 } };
    static const DWM_MOVE_RECT Short = { { 0, 30 }, { 0, 0, 64, 40 } };
    static const DWM_MOVE_RECT Far = { { 5000, 0 }, { 0, 0, 16, 16 } };
    static const DWM_MOVE_RECT Nowhere = { { 0, 0 }, { 100, 100, 110, 110 } };
    static const DWM_MOVE_RECT Chain[2] = { { { 5000, 0 }, { 0, 0, 16, 16 } }, { { 0, 0 }, { 32, 0, 48, 16 } } };
    static const DWM_MOVE_RECT Two[2] = { { { 0, 8 }, { 0, 0, 64, 40 } }, { { 0, 0 }, { 32, 40, 64, 48 } } };
    static const RECTL Strip = { 0, 40, 64, 48 }, Full = { 0, 0, W, H }, Outside = { 100, 100, 110, 110 };
    RECTL Many[64];
    ULONG i;

    for (i = 0; i < 64; i++)
        Many[i] = (RECTL){ (LONG)(i % 32) * 2, 20 + (LONG)(i / 32) * 2, (LONG)(i % 32) * 2 + 1, 21 + (LONG)(i / 32) * 2 };

    Test("damage only", PathMiniport, TRUE, &Strip, 1, NULL, 0, 0, 64 * 8);
    Test("no rectangles and no moves", PathMiniport, TRUE, NULL, 0, NULL, 0, 0, W * H);
    Test("damage outside the screen", PathMiniport, TRUE, &Outside, 1, NULL, 0, 0, W * H);
    Test("move only", PathMiniport, TRUE, NULL, 0, &Up, 1, 1, 0);
    Test("two moves", PathMiniport, TRUE, NULL, 0, Two, 2, 2, 0);
    Test("move and damage", PathMiniport, TRUE, &Strip, 1, &Up, 1, 1, 64 * 8);
    Test("move covered by damage", PathMiniport, TRUE, &Full, 1, &Up, 1, 1, W * H);
    Test("target partly outside", PathMiniport, TRUE, NULL, 0, &Off, 1, 1, 0);
    Test("source partly outside", PathMiniport, TRUE, NULL, 0, &Short, 1, 1, 64 * 40);
    Test("rejected move", PathMiniport, TRUE, NULL, 0, &Far, 1, 0, 16 * 16);
    Test("rejected move covered by damage", PathMiniport, TRUE, &Full, 1, &Far, 1, 0, W * H);
    Test("move nowhere on the screen", PathMiniport, TRUE, NULL, 0, &Nowhere, 1, 0, 0);
    Test("move out of a rejected move", PathMiniport, TRUE, NULL, 0, Chain, 2, 1, 2 * 16 * 16);
    Test("rejected move with full damage slots", PathMiniport, TRUE, Many, 64, &Far, 1, 0, 63 + 63 * 23);
    Test("full miniport", PathMiniport, FALSE, NULL, 0, &Up, 1, 0, 64 * 40);
    Test("full miniport with damage", PathMiniport, FALSE, &Strip, 1, &Up, 1, 0, W * H);
    Test("shared primary", PathSharedPrimary, TRUE, NULL, 0, &Up, 1, 0, 64 * 40);
    Test("shared primary with damage", PathSharedPrimary, TRUE, &Strip, 1, &Up, 1, 0, W * H);
    Test("firmware framebuffer", PathGop, TRUE, NULL, 0, &Up, 1, 0, 64 * 40);

    Validate("source display damage", DXGK_PRESENT_DIRTY_FLUSH, 1, 0, STATUS_SUCCESS);
    Validate("source display move only", DXGK_PRESENT_DIRTY_FLUSH, 0, 1, STATUS_SUCCESS);
    Validate("source display most moves", DXGK_PRESENT_DIRTY_FLUSH, 1, DWM_PRESENT_MAX_MOVES, STATUS_SUCCESS);
    Validate("source display too many moves", DXGK_PRESENT_DIRTY_FLUSH, 1, DWM_PRESENT_MAX_MOVES + 1, STATUS_INVALID_PARAMETER);
    Validate("source display moves without a flush", 0, 1, 1, STATUS_INVALID_PARAMETER);
    printf("%s: %d case(s), %d failure(s)\n", Failures ? "FAIL" : "PASS", Cases, Failures);
    return Failures != 0;
}
'''

program = fixture
program += extract('DxgkpClipMove')
program += extract('DxgkpAddPresentDirtyRect', False)
program += extract('DxgkpPresentSourceRects')
program += extract('DxgkpSourceDisplayCheckDirtyRects')
program += harness
failed = 0
control = display[display.index('\nDxgkpSourceDisplayControl('):]
control = control[control.index('case IOCTL_VIDEO_DXGK_PRESENT_DIRTY_RECT:'):]
control = control[:control.index('case IOCTL_VIDEO_RESET_DEVICE:')]
call = re.search(r'DxgkpPresentSourceRects\((.*?)\);', control, re.S).group(1)
if 'Input->Moves' not in call or 'Input->MoveCount' not in call:
    print('FAIL: a source display drops the moves of a present')
    failed = 1
with tempfile.TemporaryDirectory() as temp:
    source = pathlib.Path(temp) / 'test.c'
    binary = pathlib.Path(temp) / 'test'
    source.write_text(program)
    subprocess.run([args.cc, '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-unused-but-set-variable',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-o', str(binary), str(source)], check=True)
    failed |= subprocess.run([str(binary)]).returncode
sys.exit(failed)
