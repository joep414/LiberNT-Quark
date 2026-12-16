# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     DirectDraw state follows the display driver instance it belongs to
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = r'''
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define _In_
#define _In_opt_
#define _Inout_
#define _Out_
#define _Out_opt_
#define TRUE 1
#define FALSE 0
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s line %d\n", #x, __LINE__); exit(1); } } while (0)
#define DBG_DEFAULT_CHANNEL(x)
#define ERR(...) ((void)0)
#define WARN(...) ((void)0)
#define TRACE(...) ((void)0)
#define CONTAINING_RECORD(p, t, f) ((t *)((char *)(p) - offsetof(t, f)))
#define min(a, b) ((a) < (b) ? (a) : (b))
#define MAXUSHORT 0xffff
#define MAXULONG_PTR UINTPTR_MAX
#define _Out_writes_bytes_(x)
#define _Requires_lock_held_(x)
#define PagedPool 0
#define GDITAG_VIDMEM 0x47447669
#define RtlZeroMemory(p, n) memset(p, 0, n)
#define DDI_ERROR 0xffffffffu
#define HOOK_BITBLT 1
#define HOOK_STRETCHBLT 2
#define HOOK_TEXTOUT 8
#define HOOK_STROKEPATH 0x20
#define HOOK_FILLPATH 0x40
#define HOOK_LINETO 0x100
#define HOOK_COPYBITS 0x400
#define HOOK_SYNCHRONIZE 0x1000
#define HOOK_TRANSPARENTBLT 0x8000
#define HOOK_ALPHABLEND 0x10000
#define HOOK_GRADIENTFILL 0x20000
#define PDEV_DISABLED 0x40
#define NTAPI
#define APIENTRY
#define WINAPI
#define CALLBACK
#define CONST const
#define FAR
#define FORCEINLINE static inline
#define __GNU_EXTENSION __extension__
#define S_OK ((HRESULT)0)
#define _HRESULT_DEFINED
#define _NO_COM
typedef void VOID, *PVOID, *LPVOID, *HANDLE, *DHPDEV, *HDEV, *HBITMAP, *HDC, *HWND, *HSEMAPHORE;
typedef const void *LPCVOID;
typedef int BOOL, *LPBOOL;
typedef char CHAR, *LPSTR;
typedef uint16_t WCHAR, *LPWSTR, WORD, USHORT;
typedef unsigned char BOOLEAN, BYTE, UCHAR, *LPBYTE;
typedef int32_t LONG, *PLONG, *LPLONG, HRESULT, NTSTATUS, INT;
typedef uint32_t ULONG, *PULONG, FLONG, DWORD, *PDWORD, *LPDWORD, UINT;
typedef uintptr_t ULONG_PTR, SIZE_T, DWORD_PTR;
typedef intptr_t LONG_PTR;
typedef int64_t LONGLONG;
typedef uint64_t ULONGLONG;
typedef union { LONGLONG QuadPart; } LARGE_INTEGER, ULARGE_INTEGER;
typedef struct { LONG left, top, right, bottom; } RECT, RECTL, *LPRECT;
typedef struct { LONG x, y; } POINT;
typedef struct { LONG cx, cy; } SIZE;
typedef struct { BYTE peRed, peGreen, peBlue, peFlags; } PALETTEENTRY, *LPPALETTEENTRY;
typedef struct { DWORD Data1; WORD Data2, Data3; BYTE Data4[8]; } GUID, *LPGUID;
typedef struct _RGNDATA RGNDATA, *LPRGNDATA;
typedef struct _D3DNTHAL_CALLBACKS *LPD3DNTHAL_CALLBACKS;
typedef struct _D3DNTHAL_GLOBALDRIVERDATA *LPD3DNTHAL_GLOBALDRIVERDATA;
#define DEFINE_GUID(n, a, b, c, d0, d1, d2, d3, d4, d5, d6, d7) \
    static const GUID n __attribute__((unused)) = { a, b, c, { d0, d1, d2, d3, d4, d5, d6, d7 } }
#define IsEqualGUID(a, b) (!memcmp(a, b, sizeof(GUID)))
#include "ddraw.h"
#include "dvp.h"
#include "ddrawint.h"
#define __NTDDKCOMP__
#include "dmemmgr.h"
static inline LONG InterlockedIncrement(LONG *p) { return ++*p; }
typedef struct _LIST_ENTRY { struct _LIST_ENTRY *Flink, *Blink; } LIST_ENTRY, *PLIST_ENTRY;
static inline BOOLEAN IsListEmpty(LIST_ENTRY *ple) { return ple->Flink == ple; }
typedef enum { LDEV_DEVICE_DISPLAY, LDEV_DEVICE_META } LDEVTYPE;
typedef struct { LDEVTYPE ldevtype; } LDEVOBJ;
typedef struct { int Unused; } GDIINFO, DEVINFO;
typedef struct
{
    BOOL (*GetDirectDrawInfo)(DHPDEV, DD_HALINFO *, DWORD *, VIDEOMEMORY *, DWORD *, DWORD *);
    BOOL (*EnableDirectDraw)(DHPDEV, DD_CALLBACKS *, DD_SURFACECALLBACKS *, DD_PALETTECALLBACKS *);
    VOID (*DisableDirectDraw)(DHPDEV);
    BOOL (*AssertMode)(DHPDEV, BOOL);
    PVOID CreateDeviceBitmap, MovePointer;
    VOID (*CompletePDEV)(DHPDEV, HDEV);
} DRIVER_FUNCTIONS;
typedef struct _PDEVOBJ
{
    LDEVOBJ *pldev;
    DHPDEV dhpdev;
    DWORD dwAccelerationLevel;
    FLONG flFlags;
    HSEMAPHORE hsemDevLock, hsemPointer;
    PVOID pfnAsyncMovePointer, pfnMovePointer, pdmwDev;
    struct { struct { HDEV hdev; } SurfObj; } *pSurface;
    struct { DWORD StateFlags; } *pGraphicsDevice;
    GDIINFO gdiinfo;
    DEVINFO devinfo;
    DRIVER_FUNCTIONS pfn;
    struct _ENGDIRECTDRAW *pDirectDraw;
    PVOID hpalRealized;
    LIST_ENTRY DeviceBitmapList;
} PDEVOBJ, *PPDEVOBJ;
BOOL EngIsSemaphoreOwnedByCurrentThread(HSEMAPHORE h);
extern int cAllocations, cAllocationsLeft;
static inline PVOID ExAllocatePoolZero(int Pool, size_t cj, ULONG Tag)
{
    if (cAllocationsLeft == 0) return NULL;
    if (cAllocationsLeft > 0) cAllocationsLeft--;
    cAllocations++;
    return calloc(1, cj);
}
static inline VOID ExFreePoolWithTag(PVOID pv, ULONG Tag) { ASSERT(pv != NULL); cAllocations--; free(pv); }
'''

TEST = r'''
#include "win32k.h"
#include "ddobj.h"
int cAllocations, cAllocationsLeft = -1;
static int cCases, cFailures, cHeaps, cCalls, iFailCall;
static DWORD cDeclareFirst = 2, cDeclareSecond = 2;
static VIDEOMEMORY *pvmSeen;
static char Log[256];
static void Expect(const char *Name, int bOk) { cCases++; if (!bOk) { cFailures++; printf("FAIL %s (%s)\n", Name, Log); } }
static void Note(const char *What) { strcat(Log, What); strcat(Log, ";"); }

BOOLEAN VIDMEM_bInitializeHeap(PVIDEOMEMORY pvm, LONG l)
{
    ASSERT(l == 4096);
    if (pvm->fpStart == 0) { pvm->dwFlags |= VIDMEM_HEAPDISABLED; return FALSE; }
    cHeaps++; pvm->dwFlags |= VIDMEM_ISHEAP; return TRUE;
}
VOID VIDMEM_vDeleteHeap(PVIDEOMEMORY pvm) { if (pvm->dwFlags & VIDMEM_ISHEAP) cHeaps--; }

static BOOL GetDirectDrawInfo(DHPDEV dhpdev, DD_HALINFO *pHal, DWORD *pcHeaps, VIDEOMEMORY *pvm, DWORD *pcFourCC, DWORD *pdwFourCC)
{
    ASSERT(dhpdev == (DHPDEV)0x1234);
    ASSERT(pHal->dwSize == 0);
    if (++cCalls == iFailCall) return FALSE;
    pHal->dwSize = sizeof(*pHal);
    pHal->vmiData.lDisplayPitch = 4096;
    *pcHeaps = pvm ? cDeclareSecond : cDeclareFirst;
    *pcFourCC = 1;
    if (pvm) { memset(pvm, 0, 2 * sizeof(*pvm)); pvm[0].fpStart = 0x1000; pvmSeen = pvm; }
    if (pdwFourCC) pdwFourCC[0] = 0x32595559;
    return TRUE;
}
static LDEVOBJ Display = { LDEV_DEVICE_DISPLAY }, Meta = { LDEV_DEVICE_META };
static PDEVOBJ Device(void)
{
    PDEVOBJ pdev = { &Display, (DHPDEV)0x1234 };
    pdev.pfn.GetDirectDrawInfo = GetDirectDrawInfo;
    cCalls = iFailCall = 0;
    cDeclareFirst = cDeclareSecond = 2;
    return pdev;
}

#define DEVICE_LOCK(n) ((HSEMAPHORE)(ULONG_PTR)(n))
#define POINTER_LOCK(n) ((HSEMAPHORE)(ULONG_PTR)(2 + (n)))
static int acOwned[5], cLost;
BOOL EngIsSemaphoreOwnedByCurrentThread(HSEMAPHORE h) { return acOwned[(ULONG_PTR)h] != 0; }
static int DevicesOwned(void) { return (acOwned[1] != 0) + (acOwned[2] != 0); }
static int PointersOwned(void) { return (acOwned[3] != 0) + (acOwned[4] != 0); }
static VOID EngAcquireSemaphore(HSEMAPHORE h) { ASSERT((ULONG_PTR)h > 2 || PointersOwned() == 0); acOwned[(ULONG_PTR)h]++; }
static VOID EngReleaseSemaphore(HSEMAPHORE h) { ASSERT(acOwned[(ULONG_PTR)h] > 0); acOwned[(ULONG_PTR)h]--; }
static VOID *EngMovePointer;
static struct { LONG flDeviceUniq; } HandleTable, *GdiHandleTable = &HandleTable;
static BOOL bConvert = TRUE, bAssert = TRUE;
static VOID NoteLocks(const char *What) { char ach[48]; snprintf(ach, sizeof(ach), "%s %d", What, DevicesOwned()); Note(ach); }
ULONG DEVBMP_cConvertAllToDib(PPDEVOBJ ppdev)
{
    ASSERT(EngIsSemaphoreOwnedByCurrentThread(ppdev->hsemDevLock));
    ASSERT(PointersOwned() == 0);
    NoteLocks("convert");
    return bConvert ? 0 : 1;
}
VOID DDRAW_vLoseSurfaces(PPDEVOBJ ppdev)
{
    ASSERT(EngIsSemaphoreOwnedByCurrentThread(ppdev->hsemDevLock));
    if (ppdev->pDirectDraw != NULL) NoteLocks("lose");
}
static BOOL AssertMode(DHPDEV dhpdev, BOOL bEnable) { NoteLocks("mode off"); return bAssert; }
static VOID CompletePDEV(DHPDEV dhpdev, HDEV hdev) { NoteLocks("complete"); }
@FUNCTIONS@

static void TestAttach(void)
{
    PDEVOBJ a = Device(), b = Device();
    PENGDIRECTDRAW pdd;
    int n;

    a.DeviceBitmapList.Flink = a.DeviceBitmapList.Blink = &a.DeviceBitmapList;
    b.DeviceBitmapList.Flink = b.DeviceBitmapList.Blink = &b.DeviceBitmapList;
    DDRAW_vAttachDevice(&a);
    pdd = a.pDirectDraw;
    Expect("the driver describes its heaps in two calls", pdd != NULL && cCalls == 2 && pdd->cHeaps == 2 && pdd->cFourCC == 1);
    Expect("the driver allocates from the list it filled", pdd != NULL && pdd->pvmList == pvmSeen && cHeaps == 1);
    Expect("the callbacks get the driver's device", pdd != NULL && pdd->ddGlobal.dhpdev == a.dhpdev && pdd->ppdev == &a);
    b.dhpdev = (DHPDEV)0x1234;
    b.pDirectDraw = NULL;
    a.dhpdev = NULL; b.dhpdev = (DHPDEV)0x1234;
    DDRAW_vExchangeDevices(&a, &b);
    Expect("the state follows the driver instance", a.pDirectDraw == NULL && b.pDirectDraw == pdd && pdd->ppdev == &b);
    DDRAW_vDetachDevice(&a);
    DDRAW_vDetachDevice(&b);
    Expect("detaching frees everything", cAllocations == 0 && cHeaps == 0 && b.pDirectDraw == NULL);

    a = Device(); a.pfn.GetDirectDrawInfo = NULL;
    DDRAW_vAttachDevice(&a);
    Expect("a driver without DirectDraw has no state", a.pDirectDraw == NULL);
    a = Device(); a.pldev = &Meta;
    DDRAW_vAttachDevice(&a);
    Expect("the desktop of several displays has no state", a.pDirectDraw == NULL && cCalls == 0);
    a = Device(); a.dwAccelerationLevel = 3;
    DDRAW_vAttachDevice(&a);
    Expect("acceleration level 3 disables DirectDraw", a.pDirectDraw == NULL && cCalls == 0);
    for (n = 1; n <= 2; n++)
    {
        a = Device(); iFailCall = n;
        DDRAW_vAttachDevice(&a);
        Expect("a driver that fails has no state", a.pDirectDraw == NULL && cAllocations == 0 && cHeaps == 0);
    }
    for (n = 0; n < 3; n++)
    {
        a = Device(); cAllocationsLeft = n;
        DDRAW_vAttachDevice(&a);
        cAllocationsLeft = -1;
        Expect("low memory leaves no state", a.pDirectDraw == NULL && cAllocations == 0 && cHeaps == 0);
    }
    a = Device(); cDeclareSecond = 9;
    a.DeviceBitmapList.Flink = a.DeviceBitmapList.Blink = &a.DeviceBitmapList;
    DDRAW_vAttachDevice(&a);
    Expect("a driver cannot declare more heaps than it asked for", a.pDirectDraw != NULL && a.pDirectDraw->cHeaps == 2);
    DDRAW_vDetachDevice(&a);
    a = Device(); cDeclareFirst = cDeclareSecond = 0x10000;
    DDRAW_vAttachDevice(&a);
    Expect("an absurd heap count is refused", a.pDirectDraw == NULL && cAllocations == 0);
}

enum { Wddm, Bitmaps, DirectDraw };
static LIST_ENTRY aBitmap[2];
static void Prepare(PDEVOBJ *pdev, int i, int Kind)
{
    *pdev = Device();
    pdev->hsemDevLock = DEVICE_LOCK(i); pdev->hsemPointer = POINTER_LOCK(i);
    pdev->pfn.AssertMode = AssertMode; pdev->pfn.CompletePDEV = CompletePDEV;
    pdev->DeviceBitmapList.Flink = pdev->DeviceBitmapList.Blink = &pdev->DeviceBitmapList;
    if (Kind == Bitmaps)
    {
        pdev->pfn.CreateDeviceBitmap = pdev;
        pdev->DeviceBitmapList.Flink = pdev->DeviceBitmapList.Blink = &aBitmap[i - 1];
    }
    if (Kind == DirectDraw) DDRAW_vAttachDevice(pdev); else pdev->pfn.GetDirectDrawInfo = NULL;
    Log[0] = 0;
}
static void Disable(const char *Name, int Kind, BOOL bExpect, const char *Expected, FLONG flExpected)
{
    PDEVOBJ a;
    BOOL bResult;
    Prepare(&a, 1, Kind);
    bResult = PDEVOBJ_bDisableDisplay(&a);
    Expect(Name, bResult == bExpect && !strcmp(Log, Expected) && a.flFlags == flExpected && !DevicesOwned() && !PointersOwned());
    DDRAW_vDetachDevice(&a);
}
static void Exchange(const char *Name, int Kind, int Kind2, BOOL bExpect, const char *Expected)
{
    PDEVOBJ a, b;
    __typeof__(*a.pSurface) SurfaceA = {{0}}, SurfaceB = {{0}};
    PENGDIRECTDRAW pdd, pdd2;
    BOOL bResult;
    Prepare(&a, 1, Kind); Prepare(&b, 2, Kind2);
    a.pSurface = &SurfaceA; b.pSurface = &SurfaceB;
    pdd = a.pDirectDraw; pdd2 = b.pDirectDraw;
    bResult = PDEVOBJ_bDynamicModeChange(&a, &b);
    Expect(Name, bResult == bExpect && !strcmp(Log, Expected) && !DevicesOwned() && !PointersOwned() &&
           a.pDirectDraw == (bExpect ? pdd2 : pdd) && b.pDirectDraw == (bExpect ? pdd : pdd2) &&
           a.pSurface == (__typeof__(a.pSurface))(bExpect ? &SurfaceB : &SurfaceA));
    DDRAW_vDetachDevice(&a); DDRAW_vDetachDevice(&b);
}

int main(void)
{
    TestAttach();
    Disable("a WDDM display is disabled without its device lock", Wddm, TRUE, "mode off 0;", PDEV_DISABLED);
    Disable("device bitmaps leave video memory before the mode is reset", Bitmaps, TRUE, "convert 1;mode off 1;", PDEV_DISABLED);
    Disable("DirectDraw surfaces are lost before the mode is reset", DirectDraw, TRUE, "lose 1;mode off 1;", PDEV_DISABLED);
    Exchange("WDDM displays change mode without their device locks", Wddm, Wddm, TRUE, "complete 0;complete 0;");
    Exchange("device bitmaps are saved under both device locks", Bitmaps, Bitmaps, TRUE, "convert 2;convert 2;complete 2;complete 2;");
    Exchange("DirectDraw moves under both device locks", DirectDraw, DirectDraw, TRUE, "lose 2;lose 2;complete 2;complete 2;");
    Exchange("an XDDM display replaces a WDDM display under both device locks", Wddm, DirectDraw, TRUE, "lose 2;complete 2;complete 2;");
    Exchange("a WDDM display replaces an XDDM display under both device locks", DirectDraw, Wddm, TRUE, "lose 2;complete 2;complete 2;");
    bConvert = FALSE;
    Disable("a display whose bitmaps cannot be saved stays enabled", Bitmaps, FALSE, "convert 1;", 0);
    Exchange("displays whose bitmaps cannot be saved are not exchanged", Wddm, Bitmaps, FALSE, "convert 2;");
    bConvert = TRUE; bAssert = FALSE;
    Disable("a driver may refuse to reset the mode", Bitmaps, FALSE, "convert 1;mode off 1;", 0);
    printf("%d cases, %d failures\n", cCases, cFailures);
    return cFailures != 0;
}
'''


def function(source, name):
    match = re.search(r'\n((?:static\s+)?\w[\w ]*\n(?:NTAPI\n)?%s\(.*?\n}\n)' % name, source, re.S)
    assert match, name
    return match.group(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--cc', required=True)
    args = parser.parse_args()
    eng = args.root / 'subsystems/win/win32k/gdi/eng'
    pdevobj = (eng / 'pdevobj.c').read_text().replace('\r\n', '\n')
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / 'win32k.h').write_text(HEADER)
        for name in ('ddraw.h', 'dvp.h', 'ddrawint.h', 'dmemmgr.h'):
            (tmp / name).write_bytes((args.root / 'sdk/include/psdk' / name).read_bytes())
        (tmp / 'test.c').write_text(TEST.replace('@FUNCTIONS@', ''.join(
            function(pdevobj, name) for name in ('SwitchPointer', 'PDEVOBJ_bHasDeviceState', 'PDEVOBJ_bReleaseDeviceBitmaps',
                                                 'PDEVOBJ_bDisableDisplay', 'PDEVOBJ_bDynamicModeChange')
            if name != 'PDEVOBJ_bHasDeviceState' or name in pdevobj)))
        subprocess.run([args.cc, '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-variable', '-Wno-unused-function', '-Wno-missing-braces',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', str(tmp), '-I', str(eng),
                        str(tmp / 'test.c'), str(eng / 'ddobj.c'), '-o', str(tmp / 'test')], check=True)
        subprocess.run([str(tmp / 'test')], check=True)


if __name__ == '__main__':
    main()
