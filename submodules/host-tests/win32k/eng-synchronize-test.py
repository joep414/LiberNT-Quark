# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     GDI synchronizes with the display driver before it draws on or reads its surface itself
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
#include <string.h>
#define _In_
#define _In_opt_
#define _Inout_
#define APIENTRY
#define FASTCALL
#define TRUE 1
#define FALSE 0
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s\n", #x); exit(1); } } while (0)
#define DPRINT(...) ((void)0)
#define DPRINT1(...) ((void)0)
#define CONTAINING_RECORD(p, t, f) ((t *)((char *)(p) - offsetof(t, f)))
typedef void VOID, *PVOID, *HSURF, *DHSURF, *DHPDEV, *HDEV;
typedef int BOOL;
typedef unsigned char BOOLEAN, BYTE;
typedef int32_t LONG;
typedef uint32_t ULONG, FLONG, ROP4;
typedef uint16_t USHORT;
typedef struct { LONG left, top, right, bottom; } RECTL, *PRECTL;
typedef struct { LONG x, y; } POINTL, *PPOINTL;
typedef struct { LONG cx, cy; } SIZEL;
typedef struct { DHSURF dhsurf; HSURF hsurf; DHPDEV dhpdev; HDEV hdev; SIZEL sizlBitmap; ULONG cjBits; PVOID pvBits, pvScan0; LONG lDelta; ULONG iUniq, iBitmapFormat; USHORT iType, fjBitmap; } SURFOBJ;
typedef struct { ULONG iUniq; RECTL rclBounds; BYTE iDComplexity, iFComplexity, iMode, fjOptions; } CLIPOBJ;
typedef struct { ULONG iSolidColor; PVOID pvRbrush; FLONG flColorType; } BRUSHOBJ;
typedef struct XLATEOBJ XLATEOBJ;
typedef struct { int Unused; } BASEOBJECT;
typedef struct { BASEOBJECT BaseObject; SURFOBJ SurfObj; FLONG flags; } SURFACE;
typedef struct { SURFOBJ *DestSurface, *SourceSurface, *PatternSurface; XLATEOBJ *XlateSourceToDest; RECTL DestRect; POINTL SourcePoint; PVOID Brush; POINTL BrushOrigin; ROP4 Rop4; } BLTINFO, *PBLTINFO;
typedef struct
{
    BOOL (*CopyBits)(SURFOBJ *, SURFOBJ *, CLIPOBJ *, XLATEOBJ *, RECTL *, POINTL *);
    VOID (*SynchronizeSurface)(SURFOBJ *, RECTL *, FLONG);
    VOID (*Synchronize)(DHPDEV, RECTL *);
} DRIVER_FUNCTIONS;
typedef struct { struct { SURFOBJ *psoCursorBatch; } Pointer; DRIVER_FUNCTIONS DriverFunctions; } PDEVOBJ;
#define GDIDEV(pso) ((PDEVOBJ *)((pso)->hdev))
#define GDIDEVFUNCS(pso) (GDIDEV(pso)->DriverFunctions)
#define ENUM_RECT_LIMIT 32
typedef struct { ULONG c; RECTL arcl[ENUM_RECT_LIMIT]; } RECT_ENUM;
typedef BOOLEAN (*PBLTRECTFUNC)(SURFOBJ *, SURFOBJ *, SURFOBJ *, XLATEOBJ *, RECTL *, POINTL *, POINTL *, BRUSHOBJ *, POINTL *, ROP4);
enum { STYPE_BITMAP = 0, STYPE_DEVICE = 1, BMF_8BPP = 3, DC_TRIVIAL = 0, DC_RECT = 1, DC_COMPLEX = 3, CT_RECTANGLES = 0 };
enum { CD_RIGHTDOWN = 0, CD_LEFTDOWN = 1, CD_RIGHTUP = 2, CD_LEFTUP = 3, CD_ANY = 4 };
#define HOOK_BITBLT 0x1
#define HOOK_COPYBITS 0x400
#define HOOK_SYNCHRONIZE 0x1000
#define R3_OPINDEX_SRCCOPY 0xCC
#define R3_OPINDEX_PATCOPY 0xF0
#define ROP4_FROM_INDEX(i) (((i) << 8) | (i))
#define ROP4_NOOP 0xAAAA
#define ROP4_USES_SOURCE(r) ((((r) & 0xCCCC) >> 2) != ((r) & 0x3333))
#define ROP4_USES_MASK(r) (((r) & 0xFF) != ((r) >> 8))

static char Log[256];
static void Note(const char *What) { strcat(Log, What); strcat(Log, ";"); }
static SURFOBJ *SyncedSurface;
static RECTL SyncedRect;
static VOID SynchronizeSurface(SURFOBJ *pso, RECTL *prcl, FLONG fl) { Note(fl == 0 ? "sync" : "sync with a flag"); SyncedSurface = pso; if (prcl) SyncedRect = *prcl; }
static VOID Synchronize(DHPDEV dhpdev, RECTL *prcl) { Note(dhpdev == (DHPDEV)0x5eed ? "sync pdev" : "sync another pdev"); }
static BOOLEAN Blt(SURFOBJ *a, SURFOBJ *b, SURFOBJ *c, XLATEOBJ *d, RECTL *e, POINTL *f, POINTL *g, BRUSHOBJ *h, POINTL *i, ROP4 j) { Note("draw"); return TRUE; }
#define CallDibBitBlt Blt
#define BltMask Blt
#define BltPatCopy Blt
static SURFOBJ *BRUSHOBJ_psoMask(BRUSHOBJ *pbo) { return NULL; }
static VOID RECTL_vMakeWellOrdered(RECTL *r) { LONG t; if (r->left > r->right) { t = r->left; r->left = r->right; r->right = t; } if (r->top > r->bottom) { t = r->top; r->top = r->bottom; r->bottom = t; } }
static BOOL RECTL_bIsEmptyRect(const RECTL *r) { return r->left >= r->right || r->top >= r->bottom; }
static BOOL RECTL_bIntersectRect(RECTL *d, const RECTL *a, const RECTL *b)
{
    d->left = a->left > b->left ? a->left : b->left;
    d->top = a->top > b->top ? a->top : b->top;
    d->right = a->right < b->right ? a->right : b->right;
    d->bottom = a->bottom < b->bottom ? a->bottom : b->bottom;
    return !RECTL_bIsEmptyRect(d);
}
static ULONG CLIPOBJ_cEnumStart(CLIPOBJ *a, BOOL b, ULONG c, ULONG d, ULONG e) { return 0; }
static BOOL CLIPOBJ_bEnum(CLIPOBJ *a, ULONG b, ULONG *c) { return FALSE; }
static BOOL IntEngBitBlt(SURFOBJ *a, SURFOBJ *b, SURFOBJ *c, CLIPOBJ *d, XLATEOBJ *e, RECTL *f, POINTL *g, POINTL *h, BRUSHOBJ *i, POINTL *j, ROP4 k) { Note("handed to IntEngBitBlt"); return TRUE; }
static BOOLEAN CopyRect(PBLTINFO b) { Note("draw"); return TRUE; }
static struct { BOOLEAN (*DIB_BitBltSrcCopy)(PBLTINFO); } DibFunctionsForBitmapFormat[8] = { [BMF_8BPP] = { CopyRect } };
static BOOL FillSolid(SURFOBJ *pso, RECTL *prcl, ULONG iColor) { Note("draw"); return TRUE; }
'''

MAIN = r'''
static int Cases, Failures;
static SURFACE Screen, Memory;
static PDEVOBJ Device;
static BYTE Bits[64 * 64], Other[64 * 64];
static void Check(const char *Name, const char *Want)
{
    Cases++;
    if (strcmp(Log, Want))
    {
        Failures++;
        printf("FAIL %s: did \"%s\", should do \"%s\"\n", Name, Log, Want);
    }
    Log[0] = 0;
}
static void CheckRect(const char *Name, SURFOBJ *pso, LONG l, LONG t, LONG r, LONG b)
{
    Cases++;
    if (SyncedSurface != pso || SyncedRect.left != l || SyncedRect.top != t || SyncedRect.right != r || SyncedRect.bottom != b)
    {
        Failures++;
        printf("FAIL %s: synchronized the wrong area\n", Name);
    }
    SyncedSurface = NULL;
    memset(&SyncedRect, 0, sizeof(SyncedRect));
}
static void Init(SURFACE *s, BYTE *p, HDEV hdev, FLONG flags)
{
    s->SurfObj.iType = STYPE_BITMAP;
    s->SurfObj.iBitmapFormat = BMF_8BPP;
    s->SurfObj.sizlBitmap.cx = s->SurfObj.sizlBitmap.cy = 64;
    s->SurfObj.pvScan0 = s->SurfObj.pvBits = p;
    s->SurfObj.lDelta = 64;
    s->SurfObj.hdev = hdev;
    s->SurfObj.dhpdev = (DHPDEV)0x5eed;
    s->flags = flags;
}
int main(void)
{
    RECTL r = { 8, 4, 24, 12 };
    POINTL p = { 2, 3 };
    BRUSHOBJ Solid = { 7 };
    Device.DriverFunctions.SynchronizeSurface = SynchronizeSurface;
    Device.DriverFunctions.Synchronize = Synchronize;
    Init(&Screen, Bits, (HDEV)&Device, HOOK_BITBLT | HOOK_COPYBITS | HOOK_SYNCHRONIZE);
    Init(&Memory, Other, NULL, 0);

    EngBitBlt(&Screen.SurfObj, &Memory.SurfObj, NULL, NULL, NULL, &r, &p, NULL, NULL, NULL, ROP4_FROM_INDEX(R3_OPINDEX_SRCCOPY));
    Check("EngBitBlt onto the screen", "sync;draw;");
    EngBitBlt(&Screen.SurfObj, NULL, NULL, NULL, NULL, &r, NULL, NULL, &Solid, NULL, ROP4_FROM_INDEX(R3_OPINDEX_PATCOPY));
    CheckRect("EngBitBlt fill", &Screen.SurfObj, 8, 4, 24, 12);
    Check("EngBitBlt fill", "sync;draw;");
    EngBitBlt(&Memory.SurfObj, &Screen.SurfObj, NULL, NULL, NULL, &r, &p, NULL, NULL, NULL, ROP4_FROM_INDEX(R3_OPINDEX_SRCCOPY));
    CheckRect("EngBitBlt from the screen", &Screen.SurfObj, 2, 3, 18, 11);
    Check("EngBitBlt from the screen", "sync;draw;");
    EngBitBlt(&Memory.SurfObj, &Memory.SurfObj, NULL, NULL, NULL, &r, &p, NULL, NULL, NULL, ROP4_FROM_INDEX(R3_OPINDEX_SRCCOPY));
    Check("EngBitBlt between bitmaps", "draw;");

    EngCopyBits(&Screen.SurfObj, &Memory.SurfObj, NULL, NULL, &r, &p);
    CheckRect("EngCopyBits onto the screen", &Screen.SurfObj, 8, 4, 24, 12);
    Check("EngCopyBits onto the screen", "sync;draw;");
    EngCopyBits(&Memory.SurfObj, &Screen.SurfObj, NULL, NULL, &r, &p);
    CheckRect("EngCopyBits from the screen", &Screen.SurfObj, 2, 3, 18, 11);
    Check("EngCopyBits from the screen", "sync;draw;");
    EngCopyBits(&Memory.SurfObj, &Memory.SurfObj, NULL, NULL, &r, &p);
    Check("EngCopyBits between bitmaps", "draw;");

    EngEraseSurface(&Screen.SurfObj, &r, 0);
    CheckRect("EngEraseSurface", &Screen.SurfObj, 8, 4, 24, 12);
    Check("EngEraseSurface", "sync;draw;");

    Device.DriverFunctions.SynchronizeSurface = NULL;
    EngEraseSurface(&Screen.SurfObj, &r, 0);
    Check("a driver with DrvSynchronize only", "sync pdev;draw;");
    Device.DriverFunctions.SynchronizeSurface = SynchronizeSurface;

    Screen.flags &= ~HOOK_SYNCHRONIZE;
    EngEraseSurface(&Screen.SurfObj, &r, 0);
    Check("a surface that does not hook synchronization", "draw;");
    Screen.flags |= HOOK_SYNCHRONIZE;

    Device.Pointer.psoCursorBatch = &Screen.SurfObj;
    EngEraseSurface(&Screen.SurfObj, &r, 0);
    Check("the batched software pointer, already synchronized", "draw;");
    Device.Pointer.psoCursorBatch = NULL;

    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
folder = options.root / 'subsystems/win/win32k/gdi/eng'
sources = {n: (folder / n).read_text(errors='replace').replace('\r\n', '\n') for n in ('bitblt.c', 'copybits.c', 'surface.c', 'engmisc.c')}
def function(source, name):
    found = re.search(r'(?ms)^(?:[A-Za-z_][A-Za-z_ *]*\n)+' + name + r'\(.*?^\}\n', source)
    return found.group(0) if found else ''
code = [HEADER, function(sources['engmisc.c'], 'IntEngSynchronizeSurface'),
        function(sources['bitblt.c'], 'EngBitBlt'), function(sources['copybits.c'], 'EngCopyBits'),
        function(sources['surface.c'], 'EngEraseSurface'), MAIN]
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text('\n'.join(code))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-Werror=implicit-function-declaration', '-fno-strict-aliasing', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
