
if(SARCH STREQUAL "pc98")
    add_library(cportlib cport_pc98.c)
else()
    add_library(cportlib cport.c dbg2.c)
endif()
add_dependencies(cportlib xdk)
