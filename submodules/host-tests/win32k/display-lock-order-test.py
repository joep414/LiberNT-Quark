#!/usr/bin/env python3
# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     Display mode changes take the device locks of live displays before the PDEV list lock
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
#define TRUE 1
#define FALSE 0
#define _In_
#define _Inout_
#define _Out_
#define VOID void
#define NTAPI
#define FORCEINLINE static inline
#define TRACE(...) ((void)0)
#define DPRINT1(...) ((void)0)
#define ERR(...) ((void)0)
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s line %d\n", #x, __LINE__); exit(1); } } while (0)
#define RtlCopyMemory memcpy
typedef int BOOL;
typedef int32_t LONG, *PLONG;
typedef uint32_t ULONG, DWORD, FLONG;
typedef uintptr_t ULONG_PTR;
typedef void *PVOID, *HDEV, *DHPDEV;
typedef struct { const char *Name; int Held, Fresh; } LOCK, *HSEMAPHORE;
typedef struct _LIST_ENTRY { struct _LIST_ENTRY *Flink, *Blink; } LIST_ENTRY;
typedef struct { DWORD dmSize, dmDriverExtra, Mode; } DEVMODEW, *PDEVMODEW;
typedef struct { DWORD StateFlags; } GRAPHICS_DEVICE, *PGRAPHICS_DEVICE;
typedef struct { struct { HDEV hdev; } SurfObj; } SURFACE, *PSURFACE;
typedef struct { BOOL (*AssertMode)(DHPDEV, BOOL); void (*CompletePDEV)(DHPDEV, HDEV); PVOID MovePointer, CreateDeviceBitmap, DeleteDeviceBitmapEx; } DRIVER_FUNCTIONS;
typedef struct { int Unused; } GDIINFO, DEVINFO, DEVCAPS;
typedef struct _PDEVOBJ
{
    HSEMAPHORE hsemDevLock, hsemPointer;
    FLONG flFlags;
    union { DRIVER_FUNCTIONS DriverFunctions; DRIVER_FUNCTIONS pfn; };
    PVOID pfnMovePointer, pfnAsyncMovePointer, pldev, pDirectDraw, ppalSurf, hSpooler;
    DHPDEV dhpdev;
    PVOID hpalRealized;
    LIST_ENTRY DeviceBitmapList;
    PSURFACE pSurface;
    GDIINFO gdiinfo;
    DEVINFO devinfo;
    PDEVMODEW pdmwDev;
    PGRAPHICS_DEVICE pGraphicsDevice;
    ULONG dwAccelerationLevel;
    LONG cPdevRefs;
    LOCK DevLock, PointerLock;
} PDEVOBJ, *PPDEVOBJ;
typedef struct { PPDEVOBJ ppdev; } MDEVDISPLAY;
typedef struct { ULONG cDev; PPDEVOBJ ppdevGlobal; MDEVDISPLAY dev[4]; } MDEVOBJ, *PMDEVOBJ;
typedef struct { LONG flDeviceUniq; DEVCAPS DevCaps; } GDI_HANDLE_TABLE;
enum { PDEV_DISABLED = 1, PagedPool = 1, GDITAG_DEVMODE = 1, GDITAG_MDEV = 2, LDEV_DEVICE_DISPLAY = 1, LDEV_DEVICE_META = 2 };
enum { DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 1, DISPLAY_DEVICE_PRIMARY_DEVICE = 4 };

static GDI_HANDLE_TABLE TheTable, *GdiHandleTable = &TheTable;
static LOCK ListLock = { "the PDEV list" };
static HSEMAPHORE ghsemPDEV = &ListLock;
static PPDEVOBJ gppdevDetached;
static PMDEVOBJ gpmdev;
static HSEMAPHORE Held[64];
static int cHeld, Inversions, BadRelease, Cases, Failures, Serial, FailCreate;
static char First[256];
static ULONG CreatedLevel;
static int IsDevLock(HSEMAPHORE h) { return h != ghsemPDEV && strstr(h->Name, "device") != NULL; }
static void EngAcquireSemaphore(HSEMAPHORE h)
{
    if (h->Held == 0 && !h->Fresh && IsDevLock(h) && ghsemPDEV->Held)
    {
        if (!Inversions++) sprintf(First, "%s is taken while the PDEV list is owned", h->Name);
    }
    h->Held++;
    Held[cHeld++] = h;
}
#define EngAcquireSemaphoreShared EngAcquireSemaphore
static void EngReleaseSemaphore(HSEMAPHORE h) { if (cHeld == 0 || Held[--cHeld] != h) BadRelease++; h->Held--; }
static BOOL EngIsSemaphoreOwnedByCurrentThread(HSEMAPHORE h) { return h->Held != 0; }
static BOOL IsListEmpty(LIST_ENTRY *l) { return l->Flink == l; }
static int Pools;
static PVOID ExAllocatePoolWithTag(int t, size_t n, ULONG tag) { Pools++; return malloc(n); }
static PVOID ExAllocatePoolZero(int t, size_t n, ULONG tag) { Pools++; return calloc(1, n); }
static void ExFreePoolWithTag(PVOID p, ULONG tag) { Pools--; free(p); }
#define InterlockedIncrement(p) (++*(p))
static PVOID EngMovePointer;
static void SURFACE_vMoveRedirection(PPDEVOBJ From, PPDEVOBJ To) { ASSERT(From != NULL && From != To); }
static ULONG DEVBMP_cConvertAllToDib(PPDEVOBJ p) { return 0; }
static void DDRAW_vLoseSurfaces(PPDEVOBJ p) { if (p->pDirectDraw) ASSERT(p->hsemDevLock->Held); }
static void DDRAW_vExchangeDevices(PPDEVOBJ a, PPDEVOBJ b) { PVOID t = a->pDirectDraw; a->pDirectDraw = b->pDirectDraw; b->pDirectDraw = t; }
static void PDEVOBJ_vReference(PPDEVOBJ p) { p->cPdevRefs++; }
static void PDEVOBJ_vRelease(PPDEVOBJ p)
{
    EngAcquireSemaphore(ghsemPDEV);
    ASSERT(p->cPdevRefs > 0);
    p->cPdevRefs--;
    EngReleaseSemaphore(ghsemPDEV);
}
static void PDEVOBJ_vGetDeviceCaps(PPDEVOBJ p, DEVCAPS *c) { }
static PSURFACE PDEVOBJ_pSurface(PPDEVOBJ p) { return p->pSurface; }
static BOOL AssertMode(DHPDEV d, BOOL b) { return TRUE; }
static void CompletePDEV(DHPDEV d, HDEV h) { }
static ULONG EngpGetDisplayDriverAccelerationLevel(PGRAPHICS_DEVICE g) { return 0; }
static PPDEVOBJ NewPdev(const char *Name, PGRAPHICS_DEVICE pGraphicsDevice, BOOL Xddm)
{
    PPDEVOBJ p = calloc(1, sizeof(*p));
    char *Text = malloc(128);
    sprintf(Text, "the device lock of %s", Name);
    p->DevLock.Name = Text;
    p->PointerLock.Name = "a pointer lock";
    p->hsemDevLock = &p->DevLock;
    p->hsemPointer = &p->PointerLock;
    p->DeviceBitmapList.Flink = p->DeviceBitmapList.Blink = &p->DeviceBitmapList;
    p->pfn.AssertMode = AssertMode;
    p->pfn.CompletePDEV = CompletePDEV;
    p->pDirectDraw = Xddm ? p : NULL;
    p->pSurface = calloc(1, sizeof(SURFACE));
    p->pGraphicsDevice = pGraphicsDevice;
    p->pdmwDev = calloc(1, sizeof(DEVMODEW));
    p->pdmwDev->dmSize = sizeof(DEVMODEW);
    p->dhpdev = (DHPDEV)(intptr_t)++Serial;
    p->cPdevRefs = 1;
    return p;
}
static BOOL CreateXddm;
static PPDEVOBJ PDEVOBJ_Create(PGRAPHICS_DEVICE g, PDEVMODEW pdm, ULONG dwAccelerationLevel, ULONG ldevtype)
{
    PPDEVOBJ p;
    if (FailCreate && ldevtype == LDEV_DEVICE_META) return NULL;
    p = NewPdev("a new PDEV", g, CreateXddm && ldevtype == LDEV_DEVICE_DISPLAY);
    p->DevLock.Fresh = 1;
    p->dwAccelerationLevel = dwAccelerationLevel;
    if (ldevtype == LDEV_DEVICE_DISPLAY) { CreatedLevel = dwAccelerationLevel; *p->pdmwDev = *pdm; }
    return p;
}
static void MDEVOBJ_vDestroy(PMDEVOBJ p) { ExFreePoolWithTag(p, GDITAG_MDEV); }
static void Expect(const char *Name, int Ok) { Cases++; if (!Ok) { Failures++; printf("FAIL %s\n", Name); } }
static void Order(const char *Name)
{
    Cases++;
    if (Inversions || BadRelease || cHeld || ListLock.Held)
    {
        Failures++;
        printf("FAIL %s: %s (%d inversions, %d releases out of order, %d locks left)\n", Name, Inversions ? First : "locks", Inversions, BadRelease, cHeld);
    }
    Inversions = BadRelease = cHeld = 0;
    First[0] = 0;
}
'''

MAIN = r'''
static void Single(BOOL Xddm)
{
    GRAPHICS_DEVICE Screen = { 5 }, Other = { 0 };
    MDEVOBJ Desktop = { 1 };
    DEVMODEW Mode = { sizeof(Mode), 0, 7 };
    PPDEVOBJ ppdev = NewPdev("the display", &Screen, Xddm);
    CreateXddm = Xddm;
    Desktop.ppdevGlobal = Desktop.dev[0].ppdev = ppdev;
    gpmdev = &Desktop;
    ppdev->dwAccelerationLevel = 3;
    Expect("the only display changes its mode", PDEVOBJ_bSwitchMode(ppdev, &Mode) && ppdev->pdmwDev->Mode == 7 && !(ppdev->flFlags & PDEV_DISABLED));
    Expect("the new mode keeps the acceleration level", CreatedLevel == 3 && ppdev->dwAccelerationLevel == 3);
    Order("a mode change of the only display");

    gppdevDetached = NewPdev("the detached display", &Other, Xddm);
    PPDEVOBJ ppdevOld = gppdevDetached;
    DHPDEV dhpdev = ppdevOld->dhpdev;
    Expect("the desktop returns to the detached display", PDEVOBJ_bReturnToDetachedDisplay(ppdev) && gppdevDetached == NULL);
    Expect("with its driver instance and device", ppdev->dhpdev == dhpdev && ppdev->pGraphicsDevice == &Other && Other.StateFlags == 5 && Screen.StateFlags == 0);
    Expect("and the detached PDEV is released", ppdevOld->cPdevRefs == 0);
    Order("the return to the detached display");
    Expect("there is nothing to return to", !PDEVOBJ_bReturnToDetachedDisplay(ppdev));
    Order("the return without a detached display");
}
static void Multi(BOOL Xddm)
{
    GRAPHICS_DEVICE Screens[2] = { { 5 }, { 1 } };
    MDEVOBJ Desktop = { 2 };
    DEVMODEW Mode = { sizeof(Mode), 0, 9 }, Again = { sizeof(Mode), 0, 11 };
    PPDEVOBJ ppdevGlobal = NewPdev("the desktop", NULL, FALSE);
    CreateXddm = Xddm;
    Desktop.ppdevGlobal = ppdevGlobal;
    Desktop.dev[0].ppdev = NewPdev("display 1", &Screens[0], Xddm);
    Desktop.dev[1].ppdev = NewPdev("display 2", &Screens[1], Xddm);
    gpmdev = &Desktop;
    Pools = 0;
    DHPDEV dhpdev = ppdevGlobal->dhpdev;
    Expect("one of several displays changes its mode", PDEVOBJ_bSwitchMultiDisplayMode(&Desktop, Desktop.dev[1].ppdev, &Mode));
    Expect("and the desktop is rebuilt", Desktop.dev[1].ppdev->pdmwDev->Mode == 9 && ppdevGlobal->dhpdev != dhpdev && Pools == 0);
    Order("a mode change of one of several displays");
    FailCreate = 1;
    Expect("a desktop that cannot be rebuilt fails the change", !PDEVOBJ_bSwitchMultiDisplayMode(&Desktop, Desktop.dev[1].ppdev, &Again));
    Expect("and the display gets its mode back", Desktop.dev[1].ppdev->pdmwDev->Mode == 9 && Pools == 0);
    Order("a failed mode change of one of several displays");
    FailCreate = 0;

    PMDEVOBJ pmdev = ExAllocatePoolZero(PagedPool, sizeof(MDEVOBJ), GDITAG_MDEV);
    PPDEVOBJ ppdevRemaining;
    *pmdev = Desktop;
    Expect("a display leaves the desktop", PDEVOBJ_bDetachDisplay(&pmdev, Desktop.dev[1].ppdev, &ppdevRemaining) && pmdev->cDev == 1);
    Expect("the desktop is the last display", ppdevRemaining == Desktop.dev[0].ppdev && ppdevGlobal->pGraphicsDevice == &Screens[0]);
    Order("a display leaving the desktop");
}
int main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    Single(FALSE);
    Single(TRUE);
    Multi(FALSE);
    Multi(TRUE);
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
code = (options.root / 'subsystems/win/win32k/gdi/eng/pdevobj.c').read_text(encoding='latin-1').replace('\r\n', '\n')
names = ('PDEVOBJ_vEnableDisplay', 'PDEVOBJ_bHasDeviceState', 'PDEVOBJ_bReleaseDeviceBitmaps', 'PDEVOBJ_bDisableDisplay', 'SwitchPointer',
         'PDEVOBJ_bDynamicModeChange', 'PDEVOBJ_bSwitchMode', 'PDEVOBJ_bDetachDisplay', 'PDEVOBJ_bSwitchMultiDisplayMode',
         'PDEVOBJ_bExchangeDisplay', 'EngpGetDetachedPDEV', 'PDEVOBJ_bReturnToDetachedDisplay')
parts = [re.search(r'(?m)^(?:[A-Z][A-Z ]*\n|static\n)+' + name + r'\((?s:.*?)^\}\n', code).group(0) for name in names]
with tempfile.TemporaryDirectory() as temp:
    source, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    source.write_text('\n'.join([HEADER, *parts, MAIN]))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-g', '-fsanitize=address,undefined', '-Werror=implicit-function-declaration', '-o', str(binary), str(source)], check=True)
    raise SystemExit(subprocess.run([str(binary)], env={'ASAN_OPTIONS': 'detect_leaks=0'}).returncode)
