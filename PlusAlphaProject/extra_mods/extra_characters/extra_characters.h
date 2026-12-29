/* Internal interface shared by the files of the Extra Characters plugin
 * (extra_characters.c is the core; ex2/, sagat/, hayate/, blanka/, kairi/, evil_sakura/,
 * fighter_names/, select_faces/ and command_list/ hold one character or feature each). Nothing here is public to the rest of the
 * port. */
#pragma once

#include <stdint.h>

#include "ex2/ex2_fighter.h"

#define XC_RYU           0x0Cu       /* the cell Sagat's variant hangs on */
#define XC_HOKUTO        0x01u       /* the cell Hayate's variant hangs on */
#define XC_CJACK         0x08u       /* the cell Blanka's variant hangs on */
#define XC_KAIRI_ID      0x00u       /* the cell of the EX2 Kairi: his own */
#define ES_PLAYER        0x801D4EA0u /* fighter struct, side 1; +2 = fighter id */
#define ES_PLAYER_STEP   0x1528u
#define ES_OVL_WINDOW    0xB800u     /* overlay base .. fighter PAC base */

enum { XC_NONE, XC_EVIL_SAKURA, XC_SAGAT, XC_HAYATE, XC_BLANKA, XC_KAIRI };

extern const uint32_t es_ovl_base[2];   /* overlay base per side */
extern const uint32_t es_pac_base[2];   /* fighter PAC base per side */

/* shared state of Sagat (owned by sagat/sagat_model.c) */
extern uint8_t sagat_side_live[2];      /* the side's PAC in RAM is Sagat's */
extern uint8_t sagat_failed;            /* building Sagat's PAC failed: the variant is withdrawn */

/* the same for Hayate (hayate/hayate_model.c) */
extern uint8_t hayate_side_live[2];
extern uint8_t hayate_failed;

/* and for Blanka (blanka/blanka_model.c) */
extern uint8_t blanka_side_live[2];
extern uint8_t blanka_failed;

/* and for the EX2 Kairi (kairi/kairi_model.c) */
extern uint8_t kairi_side_live[2];
extern uint8_t kairi_failed;

/* core (extra_characters.c) */
int xc_ex2_disc(Ex2Disc* disc);                       /* the optional "ex2-disc" resource, when present */
int xc_loading(uint32_t side, uint8_t variant);       /* the side confirmed `variant` and is loading its cell's fighter */
/* Instruction hook shared by the fighters: the runtime keeps one callback per address and plugin, so every hook of this
 * plugin goes through here and the callbacks of an address run in the order they were added. */
void xc_site(const char* id, uint32_t address, uint32_t word, void (*callback)(struct CPUState*, uint32_t));
extern uint32_t xc_vblanks;                            /* vblanks since the start: the runtime takes one such callback per plugin */
void es_store(uint32_t side, uint32_t address, uint32_t value);   /* word write; overlay window goes through the code path */

/* Evil Sakura (evil_sakura/evil_sakura.c) */
void evil_sakura_register(const char* id);            /* sound bank hook (her growl) */
void es_apply_colors(uint32_t side);                  /* fighter PAC, right after the read */
void es_apply_teleport(uint32_t side);                /* fighter overlay, right after the read */
int es_ryu_pac(const uint8_t** data, uint32_t* size); /* Ryu's stock PAC from the player's disc (Sagat's template) */

/* Sagat (sagat/) */
void sagat_register(const char* id);                  /* instruction hooks of the whole of Sagat, in registration order */
void sagat_reset(void);                               /* plugin activation */
void sagat_sync(uint32_t side);                       /* after a state load */
void sagat_apply_pac(uint32_t side);                  /* fighter PAC, right after the read */
void sagat_apply_throws(uint32_t side);               /* fighter overlay, right after the read, in this order: */
void sagat_apply_specials(uint32_t side);
void sagat_apply_supers(uint32_t side);
void sagat_apply_voice(uint32_t side);
void sagat_voice_vblank(void);                        /* every vblank: the shots' launch sound */
void sagat_apply_motion(uint32_t side);               /* walk and jump speeds of Ryu's overlay block (11 words) */

/* Hayate (hayate/) */
void hayate_register(const char* id);
void hayate_reset(void);
void hayate_sync(uint32_t side);                      /* after a state load */
void hayate_apply_pac(uint32_t side);                 /* fighter PAC, right after the read */
void hayate_apply_moves(uint32_t side);               /* fighter overlay, right after the read, then: */
void hayate_apply_voice(uint32_t side);

/* Blanka (blanka/) */
void blanka_register(const char* id);
void blanka_reset(void);
void blanka_sync(uint32_t side);                      /* after a state load */
void blanka_apply_pac(uint32_t side);                 /* fighter PAC, right after the read */
void blanka_apply_moves(uint32_t side);               /* fighter overlay, right after the read, then: */
void blanka_apply_voice(uint32_t side);

/* The EX2 Kairi (kairi/) */
void kairi_register(const char* id);
void kairi_reset(void);
void kairi_sync(uint32_t side);                       /* after a state load */
void kairi_apply_pac(uint32_t side);                  /* fighter PAC, right after the read */
void kairi_apply_moves(uint32_t side);                /* fighter overlay, right after the read, then: */
void kairi_voice_vblank(void);                        /* every vblank: the aura's looping voice, cut when the aura is wiped */
void kairi_apply_voice(uint32_t side);

/* fight HUD names (fighter_names/fighter_names.c) */
void fighter_names_register(const char* id);
void fighter_names_reset(void);

/* select screen: face and name of the side's variant (select_faces/select_faces.c) */
uint8_t xc_shown(uint32_t side);                      /* the variant the side's panel shows, or XC_NONE */
void select_faces_face(uint32_t panel, uint32_t side, uint8_t variant);   /* the face packet was just filled */
void select_faces_register(const char* id);
void select_faces_reset(void);

/* pause menu's Command List (command_list/command_list.c) */
void command_list_register(const char* id);
