# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     Lines and polygons reach DrvStrokePath and DrvFillPath, and EngStrokePath and EngFillPath render them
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
#define _Out_
#define _In_reads_(x)
#define _In_reads_opt_(x)
#define IN
#define OUT
#define CONST const
#define APIENTRY
#define NTAPI
#define FASTCALL
#define __cdecl
#define FORCEINLINE static inline
#define TRUE 1
#define FALSE 0
#define MAXLONG 0x7fffffff
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s line %d\n", #x, __LINE__); exit(1); } } while (0)
#define C_ASSERT(x) _Static_assert(x, #x)
#define UNREFERENCED_PARAMETER(x) ((void)(x))
#define DPRINT(...) ((void)0)
#define _PRAGMA_WARNING_SUPPRESS(x)
#define FL_ZERO_MEMORY 1
#define DPRINT1(...) ((void)0)
#define CONTAINING_RECORD(p, t, f) ((t *)((char *)(p) - offsetof(t, f)))
#define FIELD_OFFSET(t, f) offsetof(t, f)
#define RtlZeroMemory(p, n) memset((p), 0, (n))
#define RtlCopyMemory(d, s, n) memcpy((d), (s), (n))
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
typedef void VOID, *PVOID, *DHPDEV, *HDEV;
typedef int BOOL, INT, *PINT;
typedef unsigned char BOOLEAN, BYTE, *PBYTE;
typedef int32_t LONG, FIX, *PLONG;
typedef int64_t LONGLONG;
typedef uint32_t ULONG, FLONG, DWORD, ROP4, MIX, *PULONG;
typedef size_t SIZE_T;
typedef float FLOATL;
typedef union { FLOATL e; LONG l; } FLOAT_LONG, *PFLOAT_LONG;
typedef struct { LONG left, top, right, bottom; } RECTL, *PRECTL;
typedef struct { LONG x, y; } POINTL, *PPOINTL, POINT, *PPOINT, *LPPOINT, POINTFIX, *PPOINTFIX, POINTFX;
typedef struct { LONG cx, cy; } SIZEL;
typedef struct { LONG iStart, iStop; } RUN;
typedef struct { POINTFIX ptfxA, ptfxB; LONG lStyleState; ULONG c; RUN arun[1]; } CLIPLINE;
typedef struct { FLONG fl; ULONG iJoin, iEndCap; FLOAT_LONG elWidth; FLOATL eMiterLimit; ULONG cstyle; PFLOAT_LONG pstyle; FLOAT_LONG elStyleState; } LINEATTRS;
typedef struct { FLONG flags; ULONG count; POINTFIX *pptfx; } PATHDATA;
typedef struct { FLONG fl; ULONG cCurves; } PATHOBJ;
typedef struct { int Unused; } XFORMOBJ;
typedef struct { DHPDEV dhpdev; HDEV hdev; SIZEL sizlBitmap; } SURFOBJ;
typedef struct { ULONG iUniq; RECTL rclBounds; BYTE iDComplexity, iFComplexity, iMode, fjOptions; } CLIPOBJ;
typedef struct { CLIPOBJ; RECTL *Rects; ULONG EnumPos, iDirection; DWORD RectCount; } XCLIPOBJ;
typedef struct { ULONG c; RECTL arcl[8]; } RECT_ENUM;
typedef struct { ULONG iSolidColor; PVOID pvRbrush; FLONG flColorType; } BRUSHOBJ;
typedef struct { FLONG flAttrs; ULONG dwStyleCount; } BRUSH, *PBRUSH;
typedef struct { BRUSHOBJ BrushObject; BRUSH *pbrush; } EBRUSHOBJ, *PEBRUSHOBJ;
typedef struct { int Unused; } BASEOBJECT;
typedef struct { SURFOBJ SurfObj; FLONG flags; } SURFACE;
typedef struct { BOOL (*LineTo)(SURFOBJ *, CLIPOBJ *, BRUSHOBJ *, LONG, LONG, LONG, LONG, RECTL *, MIX);
                 BOOL (*StrokePath)(SURFOBJ *, PATHOBJ *, CLIPOBJ *, XFORMOBJ *, BRUSHOBJ *, POINTL *, LINEATTRS *, MIX);
                 BOOL (*FillPath)(SURFOBJ *, PATHOBJ *, CLIPOBJ *, BRUSHOBJ *, POINTL *, MIX, FLONG); } DRIVER_FUNCTIONS;
typedef struct { FLONG flGraphicsCaps; } DEVINFO;
typedef struct { DRIVER_FUNCTIONS DriverFunctions; DEVINFO devinfo; } PDEVOBJ, *PPDEVOBJ;
typedef struct { BYTE jFillMode, jROP2, jBkMode; FLONG ulDirty_; } DC_ATTR, *PDC_ATTR;
typedef struct { struct { ULONG nCount; RECTL rcBound; } rdh; RECTL *Buffer; } REGION, *PREGION;
typedef struct { XCLIPOBJ co; PDC_ATTR pdcattr; struct { SURFACE *pSurface; } dclevel; FLONG fs; POINTL ptlDCOrig, ptlFillOrigin; RECTL erclClip; EBRUSHOBJ eboFill; PREGION prgnRao, prgnVis; } DC, *PDC;
#define GDIDEVFUNCS(pso) (((PDEVOBJ *)(pso)->hdev)->DriverFunctions)
enum { DC_ACCUM_APP = 1, DC_ACCUM_WMGR = 2, OPAQUE = 2, TRANSPARENT = 1, DIRTY_FILL = 1, DC_BRUSH_DIRTY = 2 };
#define FIXUP_ROP2(rop2) ((((rop2) - 1) & 0xF) + 1)
enum { PagedPool = 1, GDITAG_PATHOBJ = 2, TAG_BEZIER = 3, FILL_EDGE_ALLOC_TAG = 4 };
enum { DC_TRIVIAL = 0, DC_RECT = 1, DC_COMPLEX = 3, CT_RECTANGLES = 0, CD_RIGHTDOWN = 0, CD_LEFTDOWN = 1, CD_RIGHTUP = 2, CD_LEFTUP = 3, CD_ANY = 4 };
enum { ERROR_INVALID_PARAMETER = 87, ERROR_NOT_SUPPORTED = 50, ERROR_NOT_ENOUGH_MEMORY = 8 };
enum { PT_CLOSEFIGURE = 1, PT_LINETO = 2, PT_BEZIERTO = 4, PT_MOVETO = 6 };
enum { PD_BEGINSUBPATH = 1, PD_ENDSUBPATH = 2, PD_RESETSTYLE = 4, PD_CLOSEFIGURE = 8, PD_BEZIERS = 16 };
enum { PO_BEZIERS = 1, PO_ELLIPSE = 2, PO_ALL_INTEGERS = 4, PO_ENUM_AS_INTEGERS = 8 };
enum { LA_GEOMETRIC = 1, LA_ALTERNATE = 2, LA_STARTGAP = 4, LA_STYLED = 8 };
enum { FP_ALTERNATEMODE = 1, FP_WINDINGMODE = 2, ALTERNATE = 1, WINDING = 2 };
enum { GCAPS_BEZIERS = 1, GCAPS_ALTERNATEFILL = 4, GCAPS_WINDINGFILL = 8 };
enum { HOOK_STROKEPATH = 0x20, HOOK_FILLPATH = 0x40, HOOK_LINETO = 0x100 };
enum { BR_IS_SOLID = 0x10, BR_IS_NULL = 0x100 };
enum { R2_COPYPEN = 13, R2_XORPEN = 7, R2_NOP = 11, R3_OPINDEX_PATCOPY = 0xF0 };
#define ROP4_FROM_INDEX(x) ((x) | ((x) << 8))
#define ROP2_TO_MIX(x) (((x) << 8) | (x))
#define MIX_TO_ROP4(mix) (((mix) & 0xFFFF) == 0x0D0D ? 0xF0F0 : ((mix) & 0xFFFF))
#define DDI_ERROR 0xFFFFFFFF

enum { W = 48, H = 40 };
static BYTE Pixels[H][W];
static char Log[8192];
static void Note(const char *What) { strcat(Log, What); strcat(Log, ";"); }
static ULONG LastError;
static VOID EngSetLastError(ULONG e) { LastError = e; }
static int Allocations, FailAllocationAfter = -1;
static PVOID ExAllocatePoolWithTag(int t, SIZE_T n, ULONG tag) { if (FailAllocationAfter == 0) return NULL; if (FailAllocationAfter > 0) FailAllocationAfter--; Allocations++; return malloc(n); }
static VOID ExFreePoolWithTag(PVOID p, ULONG tag) { Allocations--; free(p); }
static PVOID EngAllocMem(ULONG f, ULONG n, ULONG tag) { PVOID p = ExAllocatePoolWithTag(1, n, tag); if (p) memset(p, 0, n); return p; }
static VOID EngFreeMem(PVOID p) { ExFreePoolWithTag(p, 0); }
typedef int (*SORTCOMP)(const void *, const void *);
static VOID EngSort(PBYTE b, ULONG s, ULONG n, SORTCOMP c) { qsort(b, n, s, c); }
static BOOL RECTL_bIsEmptyRect(const RECTL *r) { return r->left >= r->right || r->top >= r->bottom; }
static BOOL RECTL_bIntersectRect(RECTL *d, const RECTL *a, const RECTL *b)
{
    RECTL t = { max(a->left, b->left), max(a->top, b->top), min(a->right, b->right), min(a->bottom, b->bottom) };
    *d = t;
    return !RECTL_bIsEmptyRect(d);
}
static BOOL InClip(CLIPOBJ *pco, LONG x, LONG y)
{
    XCLIPOBJ *p = (XCLIPOBJ *)pco;
    ULONG i;
    if (x < 0 || y < 0 || x >= W || y >= H) return FALSE;
    if (!pco || pco->iDComplexity == DC_TRIVIAL) return TRUE;
    if (pco->iDComplexity == DC_RECT) return x >= pco->rclBounds.left && x < pco->rclBounds.right && y >= pco->rclBounds.top && y < pco->rclBounds.bottom;
    for (i = 0; i < p->RectCount; i++)
        if (x >= p->Rects[i].left && x < p->Rects[i].right && y >= p->Rects[i].top && y < p->Rects[i].bottom) return TRUE;
    return FALSE;
}
static int Blts, FailBlt;
static BOOL EngBitBlt(SURFOBJ *d, SURFOBJ *s, SURFOBJ *m, CLIPOBJ *c, PVOID x, RECTL *r, POINTL *a, POINTL *b, BRUSHOBJ *pbo, POINTL *o, ROP4 rop)
{
    LONG px, py;
    Blts++;
    if (FailBlt) return FALSE;
    if (rop != 0xF0F0) Note("unexpected rop");
    for (py = r->top; py < r->bottom; py++)
        for (px = r->left; px < r->right; px++)
            if (InClip(c, px, py)) Pixels[py][px]++;
    return TRUE;
}
static BOOL IntEngBitBlt(SURFOBJ *d, SURFOBJ *s, SURFOBJ *m, CLIPOBJ *c, PVOID x, RECTL *r, POINTL *a, POINTL *b, BRUSHOBJ *pbo, POINTL *o, ROP4 rop)
{
    Note("software span");
    return TRUE;
}
static void Plot(CLIPOBJ *c, LONG x1, LONG y1, LONG x2, LONG y2)
{
    LONG dx = abs(x2 - x1), dy = abs(y2 - y1), n = max(dx, dy), k = min(dx, dy), e = n >> 1, i;
    for (i = 0; i < n; i++)
    {
        if (InClip(c, x1, y1)) Pixels[y1][x1]++;
        e += k;
        if (dx >= dy) x1 += x2 > x1 ? 1 : x2 < x1 ? -1 : 0; else y1 += y2 > y1 ? 1 : y2 < y1 ? -1 : 0;
        if (e >= n) { e -= n; if (dx >= dy) y1 += y2 > y1 ? 1 : -1; else x1 += x2 > x1 ? 1 : -1; }
    }
}
static BOOL EngLineTo(SURFOBJ *d, CLIPOBJ *c, BRUSHOBJ *b, LONG x1, LONG y1, LONG x2, LONG y2, RECTL *r, MIX mix)
{
    if (r->left > min(x1, x2) || r->right <= max(x1, x2) || r->top > min(y1, y2) || r->bottom <= max(y1, y2)) Note("bad bounds");
    Plot(c, x1, y1, x2, y2);
    return TRUE;
}
static BOOL EngLineToWorker(SURFOBJ *d, CLIPOBJ *c, BRUSHOBJ *b, LONG x1, LONG y1, LONG x2, LONG y2, RECTL *r, MIX mix, ULONG back, LONG style)
{
    char t[64];
    sprintf(t, "software line %d,%d-%d,%d", x1, y1, x2, y2);
    Note(t);
    return TRUE;
}
static PPOINT GDI_Bezier(const POINT *p, INT c, PINT n)
{
    PPOINT r = ExAllocatePoolWithTag(1, 17 * sizeof(POINT), TAG_BEZIER);
    int i;
    if (!r) return NULL;
    for (i = 0; i <= 16; i++)
    {
        double t = i / 16.0, u = 1 - t;
        r[i].x = (LONG)(u * u * u * p[0].x + 3 * u * u * t * p[1].x + 3 * u * t * t * p[2].x + t * t * t * p[3].x);
        r[i].y = (LONG)(u * u * u * p[0].y + 3 * u * u * t * p[1].y + 3 * u * t * t * p[2].y + t * t * t * p[3].y);
    }
    *n = 17;
    return r;
}
static int Prepared, Brushes;
static RECTL Accumulated;
static VOID DC_vPrepareDCsForBlit(PDC d, const RECTL *r, PDC s, const RECTL *t) { Prepared++; }
static VOID DC_vFinishBlit(PDC d, PDC s) { Prepared--; }
static VOID DC_vUpdateFillBrush(PDC d) { }
static VOID IntUpdateBoundsRect(PDC d, RECTL *r) { Accumulated = *r; }
static VOID EBRUSHOBJ_vInit(EBRUSHOBJ *e, PBRUSH b, SURFACE *s, ULONG k, ULONG f, PVOID p) { e->pbrush = b; e->BrushObject.iSolidColor = 7; Brushes++; }
static VOID EBRUSHOBJ_vCleanup(EBRUSHOBJ *e) { Brushes--; }
static REGION TheRegion;
static PREGION IntSysCreateRectpRgn(LONG a, LONG b, LONG c, LONG d) { return &TheRegion; }
static VOID REGION_Delete(PREGION r) { }
static BOOL REGION_LPTODP(PDC d, PREGION a, PREGION b) { return TRUE; }
static INT IntGdiCombineRgn(PREGION a, PREGION b, PREGION c, INT m) { return 1; }
static BOOL REGION_bOffsetRgn(PREGION a, LONG x, LONG y) { return TRUE; }
static INT REGION_GetRgnBox(PREGION a, RECTL *r) { *r = a->rdh.rcBound; return 1; }
static VOID IntEngInitClipObj(XCLIPOBJ *c) { }
static VOID IntEngUpdateClipRegion(XCLIPOBJ *c, ULONG n, const RECTL *r, const RECTL *b) { }
static VOID IntEngFreeClipResources(XCLIPOBJ *c) { }
static BOOL IntEngPaint(SURFOBJ *s, CLIPOBJ *c, BRUSHOBJ *b, POINTL *o, MIX m) { Note("region painted"); return TRUE; }
#define RGN_AND 1
#define NT_ASSERT ASSERT
static int Cases, Failures;
static void Expect(const char *Name, int Ok) { Cases++; if (!Ok) { Failures++; printf("FAIL %s\n", Name); } }
static void Check(const char *Name, const char *Want) { Cases++; if (strcmp(Log, Want)) { Failures++; printf("FAIL %s: want [%s] got [%s]\n", Name, Want, Log); } Log[0] = 0; }
'''

MAIN = r'''
static BOOL DriverResult;
static BOOL DriverLineTo(SURFOBJ *d, CLIPOBJ *c, BRUSHOBJ *b, LONG x1, LONG y1, LONG x2, LONG y2, RECTL *r, MIX mix)
{
    char t[64];
    sprintf(t, "DrvLineTo %d,%d-%d,%d", x1, y1, x2, y2);
    Note(t);
    return DriverResult;
}
#ifdef HAVE_PATHDRAW
static void NotePath(const char *What, PATHOBJ *ppo)
{
    PATHDATA pd;
    BOOL bMore;
    char t[64];
    ULONG i;
    sprintf(t, "%s fl%x curves%u", What, ppo->fl, ppo->cCurves);
    strcat(Log, t);
    do
    {
        bMore = PATHOBJ_bEnum(ppo, &pd);
        sprintf(t, " [%x", pd.flags);
        strcat(Log, t);
        for (i = 0; i < pd.count; i++) { sprintf(t, " %d,%d", pd.pptfx[i].x, pd.pptfx[i].y); strcat(Log, t); }
        strcat(Log, "]");
    } while (bMore);
    strcat(Log, ";");
}
static BOOL DriverStrokePath(SURFOBJ *d, PATHOBJ *ppo, CLIPOBJ *c, XFORMOBJ *x, BRUSHOBJ *b, POINTL *o, LINEATTRS *a, MIX mix)
{
    if (mix != 0x0D0D || a->elWidth.l != 1 || a->fl || a->pstyle || !o) Note("bad line attributes");
    NotePath("DrvStrokePath", ppo);
    return DriverResult;
}
static BOOL DriverFillPath(SURFOBJ *d, PATHOBJ *ppo, CLIPOBJ *c, BRUSHOBJ *b, POINTL *o, MIX mix, FLONG fl)
{
    if (mix != 0x0D0D) Note("bad mix");
    NotePath(fl == FP_WINDINGMODE ? "DrvFillPath winding" : "DrvFillPath alternate", ppo);
    return DriverResult;
}
static SURFACE Screen;
static PDEVOBJ Pdev;
static RECTL ClipRects[] = { { 2, 1, 20, 9 }, { 25, 1, 46, 9 }, { 0, 9, 11, 22 }, { 17, 9, 40, 22 }, { 5, 25, 44, 39 } };
static CLIPOBJ *MakeClip(int Kind)
{
    static XCLIPOBJ x;
    RECTL Bounds = { 0, 1, 46, 39 }, Single = { 7, 6, 33, 30 };
    if (Kind == 0) return NULL;
    x.iDComplexity = Kind == 1 ? DC_TRIVIAL : Kind == 2 ? DC_RECT : DC_COMPLEX;
    x.rclBounds = Kind == 2 ? Single : Bounds;
    x.Rects = ClipRects;
    x.RectCount = 5;
    return (CLIPOBJ *)&x;
}
static unsigned Seed = 1;
static int Random(int n) { Seed = Seed * 1103515245 + 12345; return (Seed >> 16) % n; }

static int InsidePath(const POINTFIX *p, int n, int x, int y, int winding)
{
    int i, w = 0, c = 0;
    for (i = 0; i < n; i++)
    {
        const POINTFIX *a = &p[i], *b = &p[(i + 1) % n];
        int dir = 1;
        long long s;
        if (a->y == b->y) continue;
        if (a->y > b->y) { const POINTFIX *t = a; a = b; b = t; dir = -1; }
        if (y * 16 < a->y || y * 16 >= b->y) continue;
        s = (long long)(x * 16 - a->x) * (b->y - a->y) - (long long)(y * 16 - a->y) * (b->x - a->x);
        if (s >= 0) { w += dir; c++; }
    }
    return winding ? w != 0 : c & 1;
}
static void TestFillPixels(void)
{
    static BYTE Want[H][W];
    POINT apt[7];
    BRUSHOBJ Brush = { 1 };
    POINTL Org = { 0, 0 };
    int Round, Bad = 0;
    for (Round = 0; Round < 3000; Round++)
    {
        int n = 3 + Random(5), i, x, y, winding = Round & 1;
        CLIPOBJ *pco = MakeClip(Round % 4);
        ENGPATH Path;
        for (i = 0; i < n; i++) { apt[i].x = Random(64) - 8; apt[i].y = Random(56) - 8; }
        if (!ENGPATH_bInit(&Path, apt, NULL, n, NULL, TRUE, FALSE)) { Bad++; continue; }
        if (Round % 3 == 0)
            for (i = 0; i < n; i++) { Path.path.ppdFirst->pd.pptfx[i].x += Random(16); Path.path.ppdFirst->pd.pptfx[i].y += Random(16); }
        for (y = 0; y < H; y++) for (x = 0; x < W; x++)
            Want[y][x] = InClip(pco, x, y) && InsidePath(Path.path.ppdFirst->pd.pptfx, n, x, y, winding);
        memset(Pixels, 0, sizeof(Pixels));
        if (!EngFillPath(&Screen.SurfObj, &Path.epo.po, pco, &Brush, &Org, 0x0D0D, winding ? FP_WINDINGMODE : FP_ALTERNATEMODE)) Bad++;
        if (memcmp(Want, Pixels, sizeof(Want))) Bad++;
        ENGPATH_vCleanup(&Path);
    }
    Expect("EngFillPath lights each documented pixel once", Bad == 0);
    Expect("EngFillPath frees its edges", Allocations == 0);
}
static void TestFillFailures(void)
{
    POINT apt[] = { { 2, 2 }, { 30, 4 }, { 9, 33 } };
    POINT Box[] = { { 3, 4 }, { 9, 4 }, { 9, 20 }, { 3, 20 } };
    BRUSHOBJ Brush = { 1 };
    POINTL Org = { 0, 0 };
    ENGPATH Path;
    int i;
    ENGPATH_bInit(&Path, apt, NULL, 3, NULL, TRUE, FALSE);
    for (i = 0; i < 2; i++)
    {
        FailAllocationAfter = i;
        Expect("EngFillPath reports an allocation failure", !EngFillPath(&Screen.SurfObj, &Path.epo.po, NULL, &Brush, &Org, 0x0D0D, FP_ALTERNATEMODE) && LastError == ERROR_NOT_ENOUGH_MEMORY);
        FailAllocationAfter = -1;
    }
    FailBlt = 1;
    Expect("EngFillPath reports a failed blit", !EngFillPath(&Screen.SurfObj, &Path.epo.po, NULL, &Brush, &Org, 0x0D0D, FP_ALTERNATEMODE));
    FailBlt = 0;
    ENGPATH_vCleanup(&Path);
    ENGPATH_bInit(&Path, Box, NULL, 4, NULL, TRUE, FALSE);
    Blts = 0;
    EngFillPath(&Screen.SurfObj, &Path.epo.po, NULL, &Brush, &Org, 0x0D0D, FP_ALTERNATEMODE);
    Expect("a rectangle is filled with one blit", Blts == 1);
    ENGPATH_vCleanup(&Path);
    Expect("no leak after failures", Allocations == 0);
}
static void TestClipLines(void)
{
    static BYTE Want[H][W];
    LINEATTRS la = { 0 };
    int Round, Bad = 0;
    la.elWidth.l = 1;
    for (Round = 0; Round < 4000; Round++)
    {
        BYTE ajBuf[FIELD_OFFSET(CLIPLINE, arun) + 3 * sizeof(RUN)];
        CLIPLINE *pcl = (CLIPLINE *)ajBuf;
        POINT apt[5];
        int n = 2 + Random(4), i, close = Random(2) && n > 2;
        CLIPOBJ *pco = MakeClip(Round % 4);
        ENGPATH Path;
        BRUSHOBJ Brush = { 1 };
        BOOL bMore;
        ULONG r;
        for (i = 0; i < n; i++) { apt[i].x = Random(80) - 16; apt[i].y = Random(72) - 16; }
        if (!ENGPATH_bInit(&Path, apt, NULL, n, NULL, close, TRUE)) { Bad++; continue; }
        memset(Pixels, 0, sizeof(Pixels));
        if (EngStrokePath(&Screen.SurfObj, &Path.epo.po, pco, NULL, &Brush, NULL, &la, 0x0D0D) != TRUE) Bad++;
        memcpy(Want, Pixels, sizeof(Want));
        memset(Pixels, 0, sizeof(Pixels));
        for (i = 0; i + 1 < n + close; i++)
            Plot(pco, apt[i].x, apt[i].y, apt[(i + 1) % n].x, apt[(i + 1) % n].y);
        if (memcmp(Want, Pixels, sizeof(Want))) Bad++;
        memset(Pixels, 0, sizeof(Pixels));
        PATHOBJ_vEnumStartClipLines(&Path.epo.po, pco, &Screen.SurfObj, &la);
        do
        {
            LONG x1, y1, dx, dy, m, k, j;
            bMore = PATHOBJ_bEnumClipLines(&Path.epo.po, sizeof(ajBuf), pcl);
            if (pcl->c > 3) { Bad++; break; }
            x1 = pcl->ptfxA.x / 16; y1 = pcl->ptfxA.y / 16;
            dx = pcl->ptfxB.x / 16 - x1; dy = pcl->ptfxB.y / 16 - y1;
            m = max(abs(dx), abs(dy)); k = min(abs(dx), abs(dy));
            for (r = 0; r < pcl->c; r++)
                for (j = pcl->arun[r].iStart; j <= pcl->arun[r].iStop; j++)
                {
                    LONG s = (LONG)(((long long)(m >> 1) + (long long)j * k) / m);
                    LONG a = abs(dx) >= abs(dy) ? j : s, b = abs(dx) >= abs(dy) ? s : j;
                    LONG px = x1 + (dx < 0 ? -a : a), py = y1 + (dy < 0 ? -b : b);
                    if (!InClip(pco, px, py)) { Bad++; continue; }
                    Pixels[py][px]++;
                }
        } while (bMore);
        if (memcmp(Want, Pixels, sizeof(Want))) Bad++;
        ENGPATH_vCleanup(&Path);
    }
    Expect("clip line runs cover exactly the pixels GDI lights", Bad == 0);
    Check("stroke bounds hold every line", "");
    Expect("no leak after strokes", Allocations == 0);
}
static void TestBuilder(void)
{
    POINT apt[] = { { 1, 1 }, { 5, 1 }, { 5, 5 }, { 9, 9 }, { 12, 8 }, { 10, 1 }, { 4, 4 }, { 6, 6 }, { 7, 7 } };
    BYTE ajTypes[] = { PT_MOVETO, PT_LINETO, PT_LINETO | PT_CLOSEFIGURE, PT_MOVETO, PT_MOVETO, PT_LINETO, PT_BEZIERTO, PT_BEZIERTO, PT_BEZIERTO };
    BYTE ajBad[] = { PT_LINETO, PT_LINETO }, ajShort[] = { PT_MOVETO, PT_BEZIERTO, PT_BEZIERTO };
    POINT Huge[] = { { 0, 0 }, { 1 << 26, 0 } };
    POINTL Offset = { 1, 0 };
    ENGPATH Path;
    PATHDATA pd;
    Expect("ENGPATH_bInit with types", ENGPATH_bInit(&Path, apt, ajTypes, 9, &Offset, FALSE, FALSE));
    PATHOBJ_vEnumStart(&Path.epo.po);
    NotePath("path", &Path.epo.po);
    Check("subpaths, curves and the DC origin are kept", "path fl1 curves4 [b 32,16 96,16 96,80] [1 208,128 176,16] [12 80,64 112,96 128,112];");
    ENGPATH_vCleanup(&Path);
    Expect("a path must start with a move", !ENGPATH_bInit(&Path, apt, ajBad, 2, NULL, FALSE, FALSE));
    Expect("curves need three points", !ENGPATH_bInit(&Path, apt, ajShort, 3, NULL, FALSE, FALSE));
    Expect("coordinates beyond 28.4 are refused", !ENGPATH_bInit(&Path, Huge, NULL, 2, NULL, FALSE, FALSE));
    FailAllocationAfter = 0;
    Expect("ENGPATH_bInit reports an allocation failure", !ENGPATH_bInit(&Path, apt, NULL, 2, NULL, FALSE, FALSE));
    FailAllocationAfter = -1;
    ENGPATH_bInit(&Path, apt, NULL, 2, NULL, FALSE, TRUE);
    Path.epo.po.fl |= PO_ENUM_AS_INTEGERS;
    PATHOBJ_vEnumStart(&Path.epo.po);
    PATHOBJ_bEnum(&Path.epo.po, &pd);
    Expect("PO_ENUM_AS_INTEGERS returns integers", pd.count == 2 && pd.pptfx[1].x == 5 && pd.pptfx[1].y == 1);
    ENGPATH_vCleanup(&Path);
    Expect("no leak after builds", Allocations == 0);
}
static void TestStyledStroke(void)
{
    POINT apt[] = { { 1, 1 }, { 5, 1 } };
    LINEATTRS la = { LA_STYLED };
    BRUSHOBJ Brush = { 1 };
    ENGPATH Path;
    BYTE ajBuf[sizeof(CLIPLINE)];
    ENGPATH_bInit(&Path, apt, NULL, 2, NULL, FALSE, TRUE);
    Expect("an unsupported line style is an error", (ULONG)EngStrokePath(&Screen.SurfObj, &Path.epo.po, NULL, NULL, &Brush, NULL, &la, 0x0D0D) == DDI_ERROR && LastError == ERROR_NOT_SUPPORTED);
    memset(ajBuf, 0xCC, sizeof(ajBuf));
    PATHOBJ_vEnumStartClipLines(&Path.epo.po, NULL, &Screen.SurfObj, &la);
    Expect("an unsupported style enumerates no runs", !PATHOBJ_bEnumClipLines(&Path.epo.po, sizeof(ajBuf), (CLIPLINE *)ajBuf) && ((CLIPLINE *)ajBuf)->c == 0);
    ENGPATH_vCleanup(&Path);
}
static void TestPolyline(void)
{
    POINT apt[] = { { 1, 2 }, { 5, 2 }, { 5, 7 } };
    BRUSH Solid = { BR_IS_SOLID }, Dashed = { BR_IS_SOLID, 4 };
    EBRUSHOBJ ebo = { { 1 }, &Solid };
    Screen.flags = HOOK_STROKEPATH | HOOK_LINETO;
    DriverResult = TRUE;
    Expect("IntEngPolyline", IntEngPolyline(&Screen.SurfObj, MakeClip(2), &ebo.BrushObject, apt, 3, 0x0B0D, 0, TRUE));
    Check("a polyline is one DrvStrokePath call", "DrvStrokePath fl4 curves2 [3 16,32 80,32 80,112];");
    IntEngPolyline(&Screen.SurfObj, MakeClip(2), &ebo.BrushObject, apt, 3, 0x0B0D, 0, FALSE);
    Check("an advanced mode DC does not relax the line rules", "DrvStrokePath fl0 curves2 [3 16,32 80,32 80,112];");
    DriverResult = DDI_ERROR;
    Expect("a driver error fails the polyline", !IntEngPolyline(&Screen.SurfObj, MakeClip(1), &ebo.BrushObject, apt, 3, 0x0B0D, 0, TRUE));
    Check("a driver error is not retried", "DrvStrokePath fl4 curves2 [3 16,32 80,32 80,112];");
    DriverResult = FALSE;
    Expect("a refused polyline is drawn by GDI", IntEngPolyline(&Screen.SurfObj, MakeClip(1), &ebo.BrushObject, apt, 3, 0x0B0D, 0, TRUE));
    Check("a refused polyline falls back line by line",
          "DrvStrokePath fl4 curves2 [3 16,32 80,32 80,112];"
          "DrvLineTo 1,2-5,2;DrvStrokePath fl0 curves1 [3 16,32 80,32];software line 1,2-5,2;"
          "DrvLineTo 5,2-5,7;DrvStrokePath fl0 curves1 [3 80,32 80,112];software line 5,2-5,7;");
    DriverResult = TRUE;
    ebo.pbrush = &Dashed;
    IntEngPolyline(&Screen.SurfObj, MakeClip(1), &ebo.BrushObject, apt, 3, 0x0B0D, 0, TRUE);
    Check("a dashed polyline is drawn by GDI", "software line 1,2-5,2;software line 5,2-5,7;");
    ebo.pbrush = &Solid;
    Screen.flags = HOOK_STROKEPATH;
    IntEngLineToEx(&Screen.SurfObj, MakeClip(1), &ebo.BrushObject, 1, 2, 5, 2, NULL, 0x0B0D, 0, NULL);
    Check("a line uses DrvStrokePath without DrvLineTo", "DrvStrokePath fl0 curves1 [3 16,32 80,32];");
    ebo.BrushObject.iSolidColor = 0xFFFFFFFF;
    IntEngLineToEx(&Screen.SurfObj, MakeClip(1), &ebo.BrushObject, 1, 2, 5, 2, NULL, 0x0B0D, 0, NULL);
    Check("a pattern brush is not stroked by the driver", "software line 1,2-5,2;");
    Expect("no leak after polylines", Allocations == 0);
}
static void TestFillRgn(void)
{
    DC_ATTR Attr = { WINDING, R2_COPYPEN, OPAQUE };
    BRUSH Pen = { BR_IS_SOLID }, Null = { BR_IS_NULL };
    DC Dc = { 0 };
    Dc.pdcattr = &Attr;
    Dc.dclevel.pSurface = &Screen;
    Dc.eboFill.pbrush = &Pen;
    Expect("IntGdiFillRgn", IntGdiFillRgn(&Dc, &TheRegion, &Pen));
    Expect("IntGdiFillRgn releases the brush it initializes", Brushes == 0);
    Expect("IntGdiFillRgn with the DC brush", IntGdiFillRgn(&Dc, &TheRegion, NULL) && Brushes == 0);
    Check("both brushes paint", "region painted;region painted;");
    Expect("IntGdiFillRgn with a NULL brush succeeds", IntGdiFillRgn(&Dc, &TheRegion, &Null) && Brushes == 0);
    Dc.eboFill.pbrush = &Null;
    Expect("IntGdiFillRgn with a NULL DC brush succeeds", IntGdiFillRgn(&Dc, &TheRegion, NULL) && Prepared == 0);
    Check("a NULL brush paints nothing", "");
    Brushes = 0;
}
static void TestEngPath(void)
{
    PATHOBJ *ppo = EngCreatePath();
    POINTFIX apt[] = { { 16, 16 }, { 32, 16 }, { 32, 64 } };
    PATHOBJ_bMoveTo(ppo, apt[0]);
    PATHOBJ_bPolyLineTo(ppo, apt, 3);
    EngDeletePath(ppo);
    Expect("EngDeletePath frees the points of a driver path", Allocations == 0);
    FailAllocationAfter = 1;
    Expect("EngCreatePath reports an allocation failure", EngCreatePath() == NULL);
    FailAllocationAfter = -1;
    Expect("a failed EngCreatePath leaves nothing behind", Allocations == 0);
    Allocations = 0;
}
static void TestPolygon(void)
{
    POINT apt[] = { { 1, 2 }, { 5, 2 }, { 5, 4 } };
    RECTL Bounds = { 1, 2, 5, 4 };
    BRUSHOBJ Brush = { 1 };
    POINTL Org = { 0, 0 };
    DC_ATTR Attr = { ALTERNATE };
    DC Dc = { 0 };
    Dc.pdcattr = &Attr;
    Screen.flags = HOOK_FILLPATH;
    Pdev.devinfo.flGraphicsCaps = GCAPS_ALTERNATEFILL;
    DriverResult = TRUE;
    Expect("IntFillPolygon", IntFillPolygon(&Dc, &Screen, &Brush, apt, 3, Bounds, &Org, ALTERNATE, R2_COPYPEN));
    Check("a polygon is one DrvFillPath call", "DrvFillPath alternate fl0 curves2 [b 16,32 80,32 80,64];");
    DriverResult = DDI_ERROR;
    Expect("a driver error fails the polygon", !IntFillPolygon(&Dc, &Screen, &Brush, apt, 3, Bounds, &Org, ALTERNATE, R2_COPYPEN));
    Check("a driver fill error is not retried", "DrvFillPath alternate fl0 curves2 [b 16,32 80,32 80,64];");
    DriverResult = FALSE;
    Expect("a refused polygon is filled by GDI", IntFillPolygon(&Dc, &Screen, &Brush, apt, 3, Bounds, &Org, ALTERNATE, R2_COPYPEN));
    Expect("a refused polygon falls back to spans", strstr(Log, "];software span;") != NULL);
    Log[0] = 0;
    Pdev.devinfo.flGraphicsCaps = GCAPS_WINDINGFILL;
    IntFillPolygon(&Dc, &Screen, &Brush, apt, 3, Bounds, &Org, ALTERNATE, R2_COPYPEN);
    Expect("a driver without GCAPS_ALTERNATEFILL is not asked", strstr(Log, "Drv") == NULL && Log[0]);
    Log[0] = 0;
    Screen.flags = 0;
    Pdev.devinfo.flGraphicsCaps = GCAPS_ALTERNATEFILL;
    IntFillPolygon(&Dc, &Screen, &Brush, apt, 3, Bounds, &Org, ALTERNATE, R2_COPYPEN);
    Expect("a driver without HOOK_FILLPATH is not asked", strstr(Log, "Drv") == NULL && Log[0]);
    Log[0] = 0;
    Screen.flags = HOOK_FILLPATH;
    Expect("curves need GCAPS_BEZIERS", !EngpDriverFillsPaths(&Screen.SurfObj, FP_ALTERNATEMODE, TRUE));
    Expect("no leak after polygons", Allocations == 0);
}
#endif

static ENGP_DRIVER_DRAW FillPath(PDC d, PPATH p, PBRUSH b) { BOOL r; return !PATH_DriverFill(d, p, b, &r) ? EngpDriverDrawNotHandled : r ? EngpDriverDrawDone : EngpDriverDrawFailed; }
static void TestPathFill(void)
{
    POINT apt[] = { { 1, 2 }, { 9, 2 }, { 9, 6 }, { 3, 3 }, { 5, 3 }, { 5, 5 } };
    BYTE ajTypes[] = { PT_MOVETO, PT_LINETO, PT_LINETO | PT_CLOSEFIGURE, PT_MOVETO, PT_LINETO, PT_LINETO };
    DC_ATTR Attr = { WINDING, R2_COPYPEN, OPAQUE };
    BRUSH Pen = { BR_IS_SOLID }, Null = { BR_IS_NULL };
    DC Dc = { 0 };
    PATH Path = { 0 };
    const char *Want = "DrvFillPath winding fl0 curves4 [b 176,352 304,352 304,416] [3 208,368 240,368 240,400];";
    Dc.pdcattr = &Attr;
    Dc.dclevel.pSurface = &Screen;
    Dc.ptlDCOrig.x = 10; Dc.ptlDCOrig.y = 20;
    Dc.erclClip.right = 100; Dc.erclClip.bottom = 24;
    Dc.fs = DC_ACCUM_APP;
    Dc.eboFill.pbrush = &Pen;
    Path.pPoints = apt; Path.pFlags = ajTypes; Path.numEntriesUsed = 6;
    Screen.flags = HOOK_FILLPATH;
    Pdev.devinfo.flGraphicsCaps = GCAPS_WINDINGFILL;
    DriverResult = TRUE;
    Expect("a path fill the driver accepts is done", FillPath(&Dc, &Path, NULL) == EngpDriverDrawDone);
    Check("the whole path is one DrvFillPath call", Want);
    Expect("drawing bounds are accumulated inside the clip", Accumulated.left == 11 && Accumulated.top == 22 && Accumulated.right == 19 && Accumulated.bottom == 24);
    DriverResult = FALSE;
    Expect("a refused path goes back to GDI", FillPath(&Dc, &Path, &Pen) == EngpDriverDrawNotHandled);
    Check("a refused path was offered once", Want);
    DriverResult = DDI_ERROR;
    Expect("a driver error fails the path", FillPath(&Dc, &Path, &Pen) == EngpDriverDrawFailed);
    Log[0] = 0;
    Attr.jFillMode = ALTERNATE;
    Expect("the fill mode must be in the driver caps", FillPath(&Dc, &Path, &Pen) == EngpDriverDrawNotHandled);
    Check("a driver without the fill mode is not asked", "");
    Attr.jFillMode = WINDING;
    DriverResult = TRUE;
    Dc.eboFill.pbrush = &Null;
    Expect("a NULL brush fill is left to GDI", FillPath(&Dc, &Path, NULL) == EngpDriverDrawNotHandled);
    Check("a NULL brush never reaches the driver", "");
    Expect("path fills balance the DC lock", Prepared == 0);
    Expect("path fills release the temporary brush", Brushes == 0);
    Expect("no leak after path fills", Allocations == 0);
}

int main(void)
{
#ifdef HAVE_PATHDRAW
    Pdev.DriverFunctions.LineTo = DriverLineTo;
    Pdev.DriverFunctions.StrokePath = DriverStrokePath;
    Pdev.DriverFunctions.FillPath = DriverFillPath;
    Screen.SurfObj.hdev = &Pdev;
    Screen.SurfObj.sizlBitmap.cx = W;
    Screen.SurfObj.sizlBitmap.cy = H;
    TestBuilder();
    TestFillPixels();
    TestFillFailures();
    TestClipLines();
    TestStyledStroke();
    TestPolyline();
    TestPolygon();
    TestPathFill();
    TestFillRgn();
    TestEngPath();
#else
    Expect("win32k builds paths for DrvStrokePath and DrvFillPath", 0);
#endif
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
folder = options.root / 'subsystems/win/win32k/gdi'
def read(name):
    path = folder / name
    return path.read_text(errors='replace').replace('\r\n', '\n') if path.exists() else ''
def function(source, name):
    found = re.search(r'(?ms)^(?:[A-Za-z_][A-Za-z_ *]*\n|[A-Za-z_][A-Za-z_ *]* )+' + name + r'\(.*?^\}\n', source)
    return found.group(0) if found else ''
def body(source):
    return re.sub(r'(?m)^#(?:include|pragma once|undef XFORMOBJ|define NDEBUG).*\n', '', source)
pathdraw, pathh = read('eng/pathdraw.c'), read('ntgdi/path.h')
code = [HEADER]
if pathdraw:
    types = pathh[pathh.index('/* extended PATHDATA */'):pathh.index('#define  PATH_AllocPath()')]
    polyline = function(read('eng/lineto.c'), 'IntEngPolyline')
    if 'bAllIntegers' not in polyline:
        code.append('#define IntEngPolyline(a, b, c, d, e, f, g, h) (IntEngPolyline)(a, b, c, d, e, f, g)')
        polyline = polyline.replace('IntEngPolyline(', '(IntEngPolyline)(', 1)
    code += ['#define HAVE_PATHDRAW', 'typedef struct { FIX xLeft, yTop, xRight, yBottom; } RECTFX;', types,
             function(read('eng/pathobj.c'), 'PATHOBJ_vEnumStart'), function(read('eng/pathobj.c'), 'PATHOBJ_bEnum'),
             'static PPATH PATH_AllocPathWithHandle(void) { PPATH p = ExAllocatePoolWithTag(1, sizeof(PATH), 9); if (p) memset(p, 0, sizeof(*p)); return p; }',
             'static VOID GDIOBJ_vDeleteObject(BASEOBJECT *p) { ExFreePoolWithTag(p, 9); }',
             'enum { PATHTYPE_KEEPME = 1 };',
             *[function(read('eng/pathobj.c'), n) for n in ('EngCreatePath', 'EngDeletePath', 'PATHOBJ_bMoveTo', 'PATHOBJ_bPolyLineTo')],
             body(read('eng/pathdraw.h')), body(pathdraw), function(read('eng/lineto.c'), 'IntEngLineToEx'), polyline,
             'static BOOL IntEngLineTo(SURFOBJ *a, CLIPOBJ *b, BRUSHOBJ *c, LONG d, LONG e, LONG f, LONG g, RECTL *h, MIX i) { return IntEngLineToEx(a, b, c, d, e, f, g, h, i, 0, NULL); }',
             body(read('ntgdi/polyfill.c'))]
    code.append(function(read('ntgdi/bitblt.c'), 'IntGdiFillRgn'))
code.append(MAIN)
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text('\n'.join(code))
    subprocess.run([options.cc, '-std=gnu11', '-fms-extensions', '-w', '-g', '-fsanitize=address,undefined', '-Werror=implicit-function-declaration', '-fno-strict-aliasing', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)], env={'ASAN_OPTIONS': 'detect_leaks=0'}).returncode)
