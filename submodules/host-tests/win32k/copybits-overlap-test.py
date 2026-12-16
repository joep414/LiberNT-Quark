# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     EngCopyBits moves an overlapping area of one surface through a complex clip intact
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define _In_
#define _In_opt_
#define _Inout_
#define _Out_bytecap_(x)
#define APIENTRY
#define FASTCALL
#define FORCEINLINE static inline
#define TRUE 1
#define FALSE 0
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s\n", #x); exit(1); } } while (0)
#define DPRINT(...) ((void)0)
#define DPRINT1(...) ((void)0)
#define ERR(...) ((void)0)
#define min(a, b) ((a) < (b) ? (a) : (b))
#define RtlCopyMemory memcpy
#define CONTAINING_RECORD(p, t, f) ((t *)((char *)(p) - offsetof(t, f)))
#include <stddef.h>
typedef void VOID, *PVOID, *HANDLE, *HSURF, *DHSURF, *DHPDEV, *HDEV;
typedef int BOOL;
typedef unsigned char BOOLEAN, BYTE, *PBYTE;
typedef int32_t LONG;
typedef uint32_t ULONG, DWORD, FLONG, ROP4;
typedef uint16_t USHORT;
typedef struct { LONG left, top, right, bottom; } RECTL, *PRECTL;
typedef struct { LONG x, y; } POINTL, *PPOINTL;
typedef struct { LONG cx, cy; } SIZEL;
typedef struct { ULONG c; RECTL arcl[1]; } ENUMRECTS;
typedef struct { DHSURF dhsurf; HSURF hsurf; DHPDEV dhpdev; HDEV hdev; SIZEL sizlBitmap; ULONG cjBits; PVOID pvBits, pvScan0; LONG lDelta; ULONG iUniq, iBitmapFormat; USHORT iType, fjBitmap; } SURFOBJ;
typedef struct { ULONG iUniq; RECTL rclBounds; BYTE iDComplexity, iFComplexity, iMode, fjOptions; } CLIPOBJ;
typedef struct { CLIPOBJ co; RECTL *Rects; ULONG EnumPos, EnumMax, iDirection, iType; BOOL bAll; DWORD RectCount; } XCLIPOBJ;
typedef struct XLATEOBJ XLATEOBJ;
typedef struct { int Unused; } BASEOBJECT;
typedef struct { BASEOBJECT BaseObject; SURFOBJ SurfObj; FLONG flags; } SURFACE;
typedef struct { SURFOBJ *DestSurface, *SourceSurface, *PatternSurface; XLATEOBJ *XlateSourceToDest; RECTL DestRect; POINTL SourcePoint; PVOID Brush; POINTL BrushOrigin; ROP4 Rop4; } BLTINFO, *PBLTINFO;
#define ENUM_RECT_LIMIT 32
typedef struct { ULONG c; RECTL arcl[ENUM_RECT_LIMIT]; } RECT_ENUM;
typedef int (*SORTCOMP)(const void *, const void *);
enum { STYPE_BITMAP = 0, STYPE_DEVICE = 1, BMF_8BPP = 3, DC_TRIVIAL = 0, DC_RECT = 1, DC_COMPLEX = 3, CT_RECTANGLES = 0 };
enum { CD_RIGHTDOWN = 0, CD_LEFTDOWN = 1, CD_RIGHTUP = 2, CD_LEFTUP = 3, CD_ANY = 4 };
#define HOOK_BITBLT 0x1
#define HOOK_COPYBITS 0x400
#define HOOK_SYNCHRONIZE 0x1000
#define R3_OPINDEX_SRCCOPY 0xCC
#define ROP4_FROM_INDEX(i) (((i) << 8) | (i))
#define GDIDEVFUNCS(pso) (*(struct { BOOL (*CopyBits)(SURFOBJ *, SURFOBJ *, CLIPOBJ *, XLATEOBJ *, RECTL *, POINTL *); } *)0)
static void EngSort(PBYTE Buf, ULONG Size, ULONG Count, SORTCOMP Compare) { qsort(Buf, Count, Size, Compare); }
static BOOL IntEngBitBlt(SURFOBJ *a, SURFOBJ *b, SURFOBJ *c, CLIPOBJ *d, XLATEOBJ *e, RECTL *f, POINTL *g, POINTL *h, PVOID i, POINTL *j, ROP4 k) { printf("FAIL EngCopyBits handed a bitmap copy to IntEngBitBlt\n"); exit(1); }
FORCEINLINE BOOL RECTL_bIsEmptyRect(const RECTL *r) { return r->left >= r->right || r->top >= r->bottom; }
static BOOL RECTL_bIntersectRect(RECTL *d, const RECTL *a, const RECTL *b)
{
    d->left = a->left > b->left ? a->left : b->left;
    d->top = a->top > b->top ? a->top : b->top;
    d->right = a->right < b->right ? a->right : b->right;
    d->bottom = a->bottom < b->bottom ? a->bottom : b->bottom;
    return !RECTL_bIsEmptyRect(d);
}
static VOID IntEngSynchronizeSurface(SURFOBJ *pso, RECTL *prcl) { }
/* One rectangle is copied as memmove copies: rows and pixels in the order that keeps its own overlap intact */
static BOOLEAN CopyOneRect(PBLTINFO b)
{
    LONG w = b->DestRect.right - b->DestRect.left, h = b->DestRect.bottom - b->DestRect.top, y;
    for (y = 0; y < h; y++)
    {
        LONG row = b->DestRect.top <= b->SourcePoint.y ? y : h - 1 - y;
        memmove((BYTE *)b->DestSurface->pvScan0 + (b->DestRect.top + row) * b->DestSurface->lDelta + b->DestRect.left,
                (BYTE *)b->SourceSurface->pvScan0 + (b->SourcePoint.y + row) * b->SourceSurface->lDelta + b->SourcePoint.x, w);
    }
    return TRUE;
}
static struct { BOOLEAN (*DIB_BitBltSrcCopy)(PBLTINFO); } DibFunctionsForBitmapFormat[8] = { [BMF_8BPP] = { CopyOneRect } };
'''

MAIN = r'''
#define W 24
#define H 24
static BYTE Pixels[W * H], Expected[W * H];
static int Cases, Failures;
static SURFACE Screen;
/* Move the area made of Rects by (dx, dy) inside one surface, clipped to the destination rectangles */
static void Move(const char *Name, const RECTL *Rects, ULONG Count, LONG dx, LONG dy)
{
    XCLIPOBJ Clip;
    RECTL Dest, Bounds, Copy[8];
    POINTL Src;
    LONG x, y;
    ULONG i;
    for (i = 0; i < W * H; i++) Pixels[i] = (BYTE)(i * 7 + i / W);
    memcpy(Expected, Pixels, sizeof(Pixels));
    Bounds = Rects[0];
    for (i = 0; i < Count; i++)
    {
        if (Rects[i].left < Bounds.left) Bounds.left = Rects[i].left;
        if (Rects[i].top < Bounds.top) Bounds.top = Rects[i].top;
        if (Rects[i].right > Bounds.right) Bounds.right = Rects[i].right;
        if (Rects[i].bottom > Bounds.bottom) Bounds.bottom = Rects[i].bottom;
    }
    for (i = 0; i < Count; i++)
        for (y = Rects[i].top; y < Rects[i].bottom; y++)
            for (x = Rects[i].left; x < Rects[i].right; x++)
                Expected[y * W + x] = Pixels[(y - dy) * W + (x - dx)];
    memcpy(Copy, Rects, Count * sizeof(RECTL));
    memset(&Clip, 0, sizeof(Clip));
    Clip.Rects = Copy;
    Clip.RectCount = Count;
    Clip.iDirection = CD_ANY;
    Clip.co.iDComplexity = DC_COMPLEX;
    Clip.co.rclBounds = Bounds;
    Dest = Bounds;
    Src.x = Bounds.left - dx;
    Src.y = Bounds.top - dy;
    EngCopyBits(&Screen.SurfObj, &Screen.SurfObj, &Clip.co, NULL, &Dest, &Src);
    Cases++;
    if (memcmp(Pixels, Expected, sizeof(Pixels)))
    {
        Failures++;
        printf("FAIL %s: the moved area is not what it was before the move\n", Name);
    }
}
int main(void)
{
    /* Two bands, as a region holds them, with a notch so that they are separate rectangles */
    static const RECTL Stacked[] = { { 4, 4, 14, 8 }, { 4, 8, 10, 12 }, { 12, 8, 14, 12 } };
    static const RECTL Side[] = { { 4, 6, 8, 12 }, { 9, 6, 13, 12 } };
    Screen.SurfObj.iType = STYPE_BITMAP;
    Screen.SurfObj.iBitmapFormat = BMF_8BPP;
    Screen.SurfObj.sizlBitmap.cx = W;
    Screen.SurfObj.sizlBitmap.cy = H;
    Screen.SurfObj.pvScan0 = Screen.SurfObj.pvBits = Pixels;
    Screen.SurfObj.lDelta = W;
    Move("down", Stacked, 3, 0, 3);
    Move("up", Stacked, 3, 0, -3);
    Move("down and right", Stacked, 3, 2, 3);
    Move("up and left", Stacked, 3, -2, -3);
    Move("right", Side, 2, 3, 0);
    Move("left", Side, 2, -3, 0);
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
folder = options.root / 'subsystems/win/win32k/gdi/eng'
copybits, clip = ((folder / n).read_text(errors='replace').replace('\r\n', '\n') for n in ('copybits.c', 'clip.c'))
def function(source, name):
    return re.search(r'(?ms)^(?:[A-Za-z_][A-Za-z_ *]*\n)+' + name + r'\(.*?^\}\n', source).group(0)
code = [HEADER]
code += [function(clip, n) for n in ('CompareRightDown', 'CompareRightUp', 'CompareLeftDown', 'CompareLeftUp', 'CLIPOBJ_cEnumStart', 'CLIPOBJ_bEnum')]
code += [function(copybits, 'EngCopyBits'), MAIN]
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text('\n'.join(code))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-Werror=implicit-function-declaration', '-fno-strict-aliasing', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
