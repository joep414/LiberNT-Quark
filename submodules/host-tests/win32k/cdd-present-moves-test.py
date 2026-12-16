#!/usr/bin/env python3
# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     A screen-to-screen copy reaches a display-only miniport as a move and the screen stays equal to the GDI primary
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
root = pathlib.Path(args.root)
gdi = root / 'subsystems/win/win32k'


def extract(path, name, required=True):
    source = (gdi / path).read_text(encoding='latin-1').replace('\r\n', '\n')
    match = re.search(r'(?m)^(?:static +)?(?:BOOL|VOID|LONGLONG|ULONG)(?: +APIENTRY| *\nAPIENTRY| *\nNTAPI)?\n'
                      + name + r'\((?:[^;{]*?)\)\n\{\n(?s:.*?)^\}\n', source)
    if match is None:
        if required:
            raise RuntimeError(name + ' not found in ' + path)
        return ''
    return match.group(0) + '\n'


TYPES = r'''
#include <stdio.h>
#include <stddef.h>
#include <string.h>
#include <stdint.h>
typedef int BOOL, LONG, NTSTATUS;
typedef unsigned char UCHAR, BYTE, BOOLEAN, *PUCHAR;
typedef unsigned int ULONG, FLONG, ROP4;
typedef long long LONGLONG;
typedef unsigned long long ULONGLONG;
typedef uintptr_t ULONG_PTR;
typedef size_t SIZE_T;
typedef void VOID, *PVOID, *DHPDEV, *HANDLE;
#define TRUE 1
#define FALSE 0
#define IN
#define OUT
#define OPTIONAL
#define _In_
#define _Inout_
#define _In_opt_
#define _Requires_lock_held_(x)
#define APIENTRY
#define NTAPI
#define CONST const
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define MAXULONG 0xffffffffu
#define MAXLONG 0x7fffffff
#define FIELD_OFFSET(t, f) ((ULONG)offsetof(t, f))
#define RtlZeroMemory(p, n) memset((p), 0, (n))
#define RtlCopyMemory(d, s, n) memcpy((d), (s), (n))
#define DC_TRIVIAL 0
#define DC_RECT 1
#define DC_COMPLEX 3
#define XO_TRIVIAL 1
#define DSS_TIMER_EVENT 1
#define DSS_FLUSH_EVENT 2
#define DSS_RESERVED 4
#define DXGK_PRESENT_DIRTY_MAX_RECTS 64u
#define DXGK_PRESENT_DIRTY_FLUSH 4u
#define DWM_PRESENT_MAX_MOVES 8u
#define IOCTL_VIDEO_DXGK_PRESENT_DIRTY_RECT 0x920
static int Failures, Cases;
#define ASSERT(x) do { if (!(x)) { printf("assertion failed: %s\n", #x); Failures++; } } while (0)
typedef struct { LONG left, top, right, bottom; } RECTL;
typedef struct { LONG x, y; } POINTL;
'''

CDD = TYPES + r'''
#define W 64
#define H 48
typedef struct { POINTL SourcePoint; RECTL DestRect; } DWM_MOVE_RECT;
typedef struct
{
    ULONG StructSize, Flags, RectCount, SourcePitch, SourceSize;
    ULONG_PTR Source;
    ULONG MoveCount;
    DWM_MOVE_RECT Moves[DWM_PRESENT_MAX_MOVES];
    RECTL Rects[1];
} DXGK_PRESENT_DIRTY_RECTS_INPUT, *PDXGK_PRESENT_DIRTY_RECTS_INPUT;
typedef struct
{
    HANDLE hDriver;
    ULONG ScreenWidth, ScreenHeight, ScreenDelta;
    PVOID ScreenPtr;
    PVOID DxgkAdapter;
    ULONG PendingRectCount;
    RECTL PendingRects[DXGK_PRESENT_DIRTY_MAX_RECTS];
    BOOL MoveActive;
    RECTL MoveTarget;
    ULONG DrawSeq, PendingSeq, SentSeq;
    RECTL SentRect;
    ULONG PresentQueuedCount, PresentCompletedCount, PresentFailedCount, PresentRejectedCount, PresentSynchronousCount;
} RCDD_PDEV, *PRCDD_PDEV;
typedef struct { DHPDEV dhpdev; PVOID pvScan0; } SURFOBJ;
typedef struct { BYTE iDComplexity; RECTL rclBounds; } CLIPOBJ;
typedef struct { FLONG flXlate; } XLATEOBJ;
typedef struct { int Unused; } BRUSHOBJ;
#define InterlockedIncrement(p) (++*(p))

static ULONG Primary[H][W], Front[H][W], Other[H][W];
static RCDD_PDEV Pdev;
static SURFOBJ Screen, Bitmap;
static ULONG Presents, MovesSeen, DirtyPixels, AdapterPresents, AdapterPixels;
static BOOL RejectMoves, RejectAll, EngineFlushes, EngineFails;
static VOID APIENTRY RcddSynchronizeSurface(SURFOBJ *pso, RECTL *prcl, FLONG fl);

static VOID CopyDirty(const RECTL *r, ULONG *Pixels)
{
    LONG x, y;
    for (y = max(r->top, 0); y < min(r->bottom, H); y++)
        for (x = max(r->left, 0); x < min(r->right, W); x++)
        {
            Front[y][x] = Primary[y][x];
            ++*Pixels;
        }
}

static BOOL RcddDxgkPresent(PRCDD_PDEV ppdev, const RECTL *prcl, ULONG Count)
{
    ULONG i;
    (void)ppdev;
    AdapterPresents++;
    if (Count == 0)
        printf("FAIL: whole-screen present through the adapter interface\n"), Failures++;
    for (i = 0; i < Count; i++)
        CopyDirty(&prcl[i], &AdapterPixels);
    return TRUE;
}

static ULONG EngDeviceIoControl(HANDLE h, ULONG Code, PVOID In, ULONG InSize, PVOID Out, ULONG OutSize, ULONG *Ret)
{
    PDXGK_PRESENT_DIRTY_RECTS_INPUT Input = In;
    static ULONG Old[H][W];
    LONG x, y;
    ULONG i;

    (void)h; (void)Out; (void)OutSize; *Ret = 0;
    ASSERT(Code == IOCTL_VIDEO_DXGK_PRESENT_DIRTY_RECT);
    ASSERT(InSize == Input->StructSize);
    ASSERT(Input->MoveCount <= DWM_PRESENT_MAX_MOVES);
    ASSERT(Input->MoveCount == 0 || (Input->Flags & DXGK_PRESENT_DIRTY_FLUSH));
    if (RejectAll || (RejectMoves && Input->MoveCount != 0))
        return 1;
    if (!(Input->Flags & DXGK_PRESENT_DIRTY_FLUSH))
        return 0;
    Presents++;
    for (i = 0; i < Input->MoveCount; i++)
    {
        const DWM_MOVE_RECT *m = &Input->Moves[i];
        LONG dx = m->SourcePoint.x - m->DestRect.left, dy = m->SourcePoint.y - m->DestRect.top;

        MovesSeen++;
        memcpy(Old, Front, sizeof(Old));
        for (y = m->DestRect.top; y < m->DestRect.bottom; y++)
            for (x = m->DestRect.left; x < m->DestRect.right; x++)
            {
                if (x < 0 || y < 0 || x >= W || y >= H || x + dx < 0 || y + dy < 0 || x + dx >= W || y + dy >= H)
                {
                    printf("FAIL: move outside the screen\n");
                    Failures++;
                    return 0;
                }
                Front[y][x] = Old[y + dy][x + dx];
            }
    }
    for (i = 0; i < Input->RectCount; i++)
        CopyDirty(&Input->Rects[i], &DirtyPixels);
    return 0;
}

static BOOL RcddAcquireScreenRead(SURFOBJ *d, SURFOBJ **s, CONST RECTL *r, CONST POINTL *p, PRCDD_PDEV *l)
{ (void)d; (void)s; (void)r; (void)p; *l = NULL; return TRUE; }
static VOID RcddReleaseScreenRead(PRCDD_PDEV l) { (void)l; }

static BOOL EngineCopy(SURFOBJ *d, SURFOBJ *s, CLIPOBJ *pco, XLATEOBJ *pxlo, RECTL *r, POINTL *p)
{
    static ULONG Old[H][W];
    ULONG (*Dst)[W] = d->pvScan0;
    RECTL Flush = *r;
    LONG x, y;

    if (EngineFails)
        return FALSE;
    if (s != NULL)
        memcpy(Old, s->pvScan0, sizeof(Old));
    for (y = max(r->top, 0); y < min(r->bottom, H); y++)
        for (x = max(r->left, 0); x < min(r->right, W); x++)
        {
            LONG sx = p ? x - r->left + p->x : 0, sy = p ? y - r->top + p->y : 0;
            if (sx < 0 || sy < 0 || sx >= W || sy >= H)
                continue;
            if (pco && pco->iDComplexity != DC_TRIVIAL &&
                (x < pco->rclBounds.left || x >= pco->rclBounds.right || y < pco->rclBounds.top || y >= pco->rclBounds.bottom))
                continue;
            if (pco && pco->iDComplexity == DC_COMPLEX && ((x ^ y) & 1))
                continue;
            Dst[y][x] = (s ? Old[sy][sx] : 0x77) ^ (pxlo && !(pxlo->flXlate & XO_TRIVIAL) ? 0x5555 : 0);
        }
    if (EngineFlushes && d == &Screen)
        RcddSynchronizeSurface(d, &Flush, DSS_FLUSH_EVENT);
    return TRUE;
}
static BOOL EngCopyBits(SURFOBJ *d, SURFOBJ *s, CLIPOBJ *c, XLATEOBJ *x, RECTL *r, POINTL *p) { return EngineCopy(d, s, c, x, r, p); }
static BOOL EngBitBlt(SURFOBJ *d, SURFOBJ *s, SURFOBJ *m, CLIPOBJ *c, XLATEOBJ *x, RECTL *r, POINTL *p, POINTL *pm, BRUSHOBJ *b, POINTL *pb, ROP4 rop)
{ XLATEOBJ Invert = { 0 }; (void)m; (void)pm; (void)b; (void)pb; return EngineCopy(d, s, c, rop == 0xCCCC ? x : &Invert, r, p); }
'''

CDD_NAMES = ['RcddRectContains', 'RcddNotifyDirtyRects', 'RcddRectArea', 'RcddRectUnion', 'RcddAccumulateRect', 'RcddAccumulateDirtyRect',
             'RcddPublishPending', 'RcddPresentEx', 'RcddPresent', 'RcddBeginDraw', 'RcddPresentTarget']
CDD_NEW = ['RcddBeginMove', 'RcddPublishMove', 'RcddEndMove']

CDD_TESTS = r'''
static ULONG Seed = 1;
static ULONG Random(ULONG n) { Seed = Seed * 1103515245u + 12345u; return (Seed >> 16) % n; }

static VOID Reset(VOID)
{
    ULONG i;
    memset(&Pdev, 0, sizeof(Pdev));
    Pdev.ScreenWidth = W; Pdev.ScreenHeight = H; Pdev.ScreenDelta = W * 4; Pdev.ScreenPtr = Primary;
    Screen.dhpdev = &Pdev; Screen.pvScan0 = Primary;
    Bitmap.dhpdev = NULL; Bitmap.pvScan0 = Other;
    for (i = 0; i < W * H; i++)
        (&Primary[0][0])[i] = (&Front[0][0])[i] = i * 2654435761u, (&Other[0][0])[i] = ~i;
    Presents = MovesSeen = DirtyPixels = AdapterPresents = AdapterPixels = 0;
    RejectMoves = RejectAll = EngineFails = FALSE;
    EngineFlushes = TRUE;
}

static VOID Check(const char *Name, ULONG Moves, ULONG MaxDirty)
{
    Cases++;
    RcddSynchronizeSurface(&Screen, NULL, DSS_FLUSH_EVENT);
    if (memcmp(Primary, Front, sizeof(Front)) != 0)
        printf("FAIL %s: the screen differs from the primary\n", Name), Failures++;
    if (MovesSeen != Moves)
        printf("FAIL %s: %u move(s), expected %u\n", Name, MovesSeen, Moves), Failures++;
    if (DirtyPixels > MaxDirty)
        printf("FAIL %s: %u dirty pixel(s), expected at most %u\n", Name, DirtyPixels, MaxDirty), Failures++;
    if (Pdev.PendingRectCount != 0 || Pdev.MoveActive)
        printf("FAIL %s: state left behind\n", Name), Failures++;
}

static BOOL Copy(SURFOBJ *Src, CLIPOBJ *Clip, XLATEOBJ *Xlate, LONG l, LONG t, LONG r, LONG b, LONG sx, LONG sy)
{
    RECTL Dst = { l, t, r, b };
    POINTL Pt = { sx, sy };
    return RcddCopyBits(&Screen, Src, Clip, Xlate, &Dst, &Pt);
}

static BOOL Blt(SURFOBJ *Src, SURFOBJ *Mask, CLIPOBJ *Clip, XLATEOBJ *Xlate, LONG l, LONG t, LONG r, LONG b, LONG sx, LONG sy, ROP4 Rop)
{
    RECTL Dst = { l, t, r, b };
    POINTL Pt = { sx, sy };
    return RcddBitBlt(&Screen, Src, Mask, Clip, Xlate, &Dst, &Pt, NULL, NULL, NULL, Rop);
}

static VOID Erase(LONG l, LONG t, LONG r, LONG b)
{
    RECTL Rect = { l, t, r, b };
    LONG x, y;
    for (y = t; y < b; y++)
        for (x = l; x < r; x++)
            Primary[y][x] = 0xE0E0E0;
    RcddSynchronizeSurface(&Screen, &Rect, DSS_RESERVED);
}

int main(void)
{
    CLIPOBJ Trivial = { DC_TRIVIAL, { 0, 0, 0, 0 } }, Rect = { DC_RECT, { 10, 4, 30, 20 } }, Complex = { DC_COMPLEX, { 0, 0, W, H } };
    XLATEOBJ Same = { XO_TRIVIAL }, Change = { 0 };
    ULONG Flushes, i, Round;

    for (Flushes = 0; Flushes < 2; Flushes++)
    {
#define START() (Reset(), EngineFlushes = Flushes)
        START(); Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); Check("scroll up", 1, 0);
        START(); Copy(&Screen, &Trivial, &Same, 0, 8, 64, 48, 0, 0); Check("scroll down", 1, 0);
        START(); Blt(&Screen, NULL, NULL, NULL, 0, 0, 50, 48, 14, 0, 0xCCCC); Check("blit scroll", 1, 0);
        START(); Copy(&Screen, &Rect, NULL, 0, 0, 60, 40, 4, 8); Check("rectangle clip", 1, 0);
        START(); Copy(&Screen, &Rect, NULL, -20, -10, 70, 60, -14, -2); Check("overhanging target", 1, 0);
        START(); Copy(&Screen, &Complex, NULL, 0, 0, 64, 40, 0, 8); Check("complex clip", 0, 64 * 40);
        START(); Copy(&Screen, NULL, &Change, 0, 0, 64, 40, 0, 8); Check("colour translation", 0, 64 * 40);
        START(); Copy(&Bitmap, NULL, NULL, 0, 0, 64, 40, 0, 8); Check("other source", 0, 64 * 40);
        START(); Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 20); Check("source past the screen", 0, 64 * 40);
        START(); Copy(&Screen, NULL, NULL, 0, 0, 64, 40, -8, 0); Check("source before the screen", 0, 64 * 40);
        START(); Blt(&Screen, NULL, NULL, NULL, 0, 0, 64, 40, 0, 8, 0x3333); Check("other rop", 0, 64 * 40);
        START(); Blt(&Screen, &Bitmap, NULL, NULL, 0, 0, 64, 40, 0, 8, 0xCCCC); Check("mask", 0, 64 * 40);

        START(); Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); Copy(&Bitmap, NULL, NULL, 0, 40, 64, 48, 0, 0);
        Check("scroll and exposed strip", 1, 64 * 8);
        START(); EngineFlushes = FALSE; Copy(&Bitmap, NULL, NULL, 8, 20, 16, 28, 0, 0); EngineFlushes = Flushes;
        Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); Check("pending damage in the source", 1, 64 * 3 + 64);
        START(); EngineFlushes = FALSE; Copy(&Bitmap, NULL, NULL, 8, 2, 16, 6, 0, 0); EngineFlushes = Flushes;
        Copy(&Screen, NULL, NULL, 0, 0, 64, 16, 0, 24); Check("pending damage in the target", 1, 32);
        START(); Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); Copy(&Bitmap, NULL, NULL, 8, 8, 24, 24, 0, 0);
        Check("later drawing over source and target", 1, 256);
        START(); Erase(10, 20, 20, 30); Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8);
        Check("erased software pointer in the source", 1, 400);
        START(); for (i = 0; i < 20; i++) Copy(&Screen, NULL, NULL, 0, 0, 64, 47, 0, 1);
        Check("more moves than one present holds", 20, 0);

        START(); RejectMoves = TRUE; Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); Check("refused move", 0, 64 * 40);
        START(); RejectAll = TRUE; Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); RejectAll = FALSE; Check("failed present", 0, 64 * 40);
        START(); RejectAll = TRUE; Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); RejectAll = FALSE;
        Copy(&Screen, NULL, NULL, 0, 8, 64, 48, 0, 0); Check("move after a failed present", 1, 64 * 48);
        START(); EngineFails = TRUE; Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); EngineFails = FALSE; Check("failed copy", 0, 64 * 40);
        START(); Pdev.DxgkAdapter = &Pdev; Copy(&Screen, NULL, NULL, 0, 0, 64, 40, 0, 8); Check("adapter interface", 0, 0);
        if (AdapterPixels != 64 * 40)
            printf("FAIL adapter interface: %u pixel(s)\n", AdapterPixels), Failures++;
    }

    for (Round = 0; Round < 2000; Round++)
    {
        Reset();
        for (i = 0; i < 12; i++)
        {
            LONG l = (LONG)Random(80) - 8, t = (LONG)Random(60) - 6, w = 1 + Random(50), h = 1 + Random(40);

            EngineFlushes = Random(2);
            RejectMoves = Random(8) == 0;
            RejectAll = Random(8) == 0;
            Rect.rclBounds.left = Random(W - 1);
            Rect.rclBounds.top = Random(H - 1);
            Rect.rclBounds.right = Rect.rclBounds.left + 1 + Random(W - Rect.rclBounds.left);
            Rect.rclBounds.bottom = Rect.rclBounds.top + 1 + Random(H - Rect.rclBounds.top);
            if (Random(6) == 0)
                Erase(Rect.rclBounds.left, Rect.rclBounds.top, Rect.rclBounds.right, Rect.rclBounds.bottom);
            Copy(Random(3) ? &Screen : &Bitmap, Random(2) ? &Rect : NULL, NULL, l, t, l + w, t + h, (LONG)Random(80) - 8, (LONG)Random(60) - 6);
        }
        RejectMoves = RejectAll = FALSE;
        Check("random sequence", MovesSeen, MAXULONG);
        if (Failures > 20)
            break;
    }
    printf("%s cdd: %d case(s), %d failure(s)\n", Failures ? "FAIL" : "PASS", Cases, Failures);
    return Failures != 0;
}
'''

POINTER = TYPES + r'''
#define PDEV_SOFTWARE_POINTER 1
#define PDEV_HARDWARE_POINTER 2
typedef struct { int Unused; } SURFOBJ;
typedef struct { SURFOBJ SurfObj; } SURFACE;
typedef struct { RECTL Exclude; SURFOBJ *psoSafetyBatch; } GDIPOINTER;
typedef VOID (*PFN_MOVE)(SURFOBJ *, LONG, LONG, RECTL *);
typedef VOID (*PFN_SYNC)(SURFOBJ *, RECTL *, FLONG);
typedef struct { PFN_SYNC SynchronizeSurface; } FUNCS;
typedef struct { GDIPOINTER Pointer; SURFACE *pSurface; FLONG flFlags; LONG SafetyRemoveCount, SafetyRemoveLevel; PFN_MOVE pfnMovePointer; } PDEVOBJ, *PPDEVOBJ;
static FUNCS Functions;
#define GDIDEVFUNCS(pso) Functions
static BOOL Batch;
static int Erased, Reported;
static RECTL Seen;
static FLONG SeenFlags;
static BOOL IntCanBatchMousePointer(PDEVOBJ *p, SURFOBJ *s) { (void)p; (void)s; return Batch; }
static VOID EngMovePointer(SURFOBJ *s, LONG x, LONG y, RECTL *r) { (void)s; (void)y; (void)r; if (x == -1) Erased++; }
static VOID Sync(SURFOBJ *s, RECTL *r, FLONG fl) { (void)s; if (Erased) Reported++; Seen = *r; SeenFlags = fl; }
'''

POINTER_TESTS = r'''
int main(void)
{
    SURFACE Surface;
    PDEVOBJ Pdev;
    int Case;

    Functions.SynchronizeSurface = Sync;
    for (Case = 0; Case < 4; Case++)
    {
        BOOL Expected = Case == 0;

        memset(&Pdev, 0, sizeof(Pdev));
        Pdev.pSurface = &Surface;
        Pdev.pfnMovePointer = EngMovePointer;
        Pdev.flFlags = Case == 1 ? PDEV_HARDWARE_POINTER : PDEV_SOFTWARE_POINTER;
        Pdev.Pointer.Exclude = (RECTL){ 10, 20, 30, 40 };
        Batch = Case != 2;
        Erased = Reported = 0;
        if (Case == 3)
            MouseSafetyOnDrawStart(&Pdev, 50, 50, 60, 60);
        else
            MouseSafetyOnDrawStart(&Pdev, 0, 0, 60, 60);
        Cases++;
        if (Reported != Expected || (Expected && (memcmp(&Seen, &Pdev.Pointer.Exclude, sizeof(Seen)) != 0 || SeenFlags != DSS_RESERVED)))
            printf("FAIL pointer case %d: reported %d, flags %u\n", Case, Reported, SeenFlags), Failures++;
    }
    printf("%s pointer: %d case(s), %d failure(s)\n", Failures ? "FAIL" : "PASS", Cases, Failures);
    return Failures != 0;
}
'''


def run(program, name, temp):
    source = pathlib.Path(temp) / (name + '.c')
    binary = pathlib.Path(temp) / name
    source.write_text(program)
    subprocess.run([args.cc, '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-o', str(binary), str(source)], check=True)
    return subprocess.run([str(binary)]).returncode


present = 'drivers/displays/cdd/present.c'
program = CDD
program += ''.join(extract(present, name) for name in CDD_NAMES)
program += ''.join(extract(present, name, False) for name in CDD_NEW)
program += extract(present, 'RcddBitBlt') + extract(present, 'RcddCopyBits') + extract(present, 'RcddSynchronizeSurface')
program += CDD_TESTS
with tempfile.TemporaryDirectory() as temp:
    result = run(program, 'cdd', temp)
    result |= run(POINTER + extract('gdi/eng/mouse.c', 'MouseSafetyOnDrawStart') + POINTER_TESTS, 'pointer', temp)
sys.exit(result)
