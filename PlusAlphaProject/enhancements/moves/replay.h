#ifndef SFEX_MOVE_REPLAY_H
#define SFEX_MOVE_REPLAY_H
#include <stdint.h>

/* SLUS-00548. The arcade game's native recorder writes (buttons:10,
 * duration:6) at 80159bf8 and its replay steps those runs at 80159810.
 * The sim tick is saved/restored at 801517a0/80151c78. The player's current
 * input has already been sampled by the time the move parser runs. */
enum { REPLAY_FLAGS=0x1d3bed, SIM_TICK=0x1d3bec, INPUT_RUNS=0x1c2e28,
       WRITE_RUN=0x1c3628, READ_RUN=0x1ebbfc, RUN_LEFT=0x1ebbf0,
       FOE_ID=0x1d63ca, REPLAY_LIMIT=256 };
struct ReplayEvent {
    uint32_t run;
    uint16_t strength;
    uint8_t elapsed, tick, foe, slot, fighter;
};
static struct ReplayEvent events[REPLAY_LIMIT];
static uint16_t history_head, history_used;
static uint16_t replay_last=REPLAY_LIMIT;
static uint32_t write_sequence;
static uint16_t write_index=1024;

static uint16_t input_u16(const unsigned char *p) {
    return (uint16_t)(p[0]|((unsigned)p[1]<<8));
}

/* The native RLE buffer has only 1024 runs. Generation prevents a gesture
 * from an earlier lap of the ring from appearing when the same array index,
 * sim tick and duration recur in a long round. Observe once per live frame
 * even in the absence of a new gesture. */
static void replay_track_writer(const unsigned char *ram) {
    unsigned now=input_u16(ram+WRITE_RUN)&1023;
    if(write_index==1024) write_sequence=now+1024;
    else write_sequence+=(now-write_index)&1023u;
    write_index=(uint16_t)now;
}

static int input_timeline(const unsigned char *ram,int playback, unsigned *index,unsigned *elapsed) {
    unsigned i=input_u16(ram+(playback?READ_RUN:WRITE_RUN))&1023;
    unsigned count=ram[INPUT_RUNS+2*i]&63;
    if (playback) {
        unsigned remaining=ram[RUN_LEFT];
        if (remaining>count) return 0;
        if (count==remaining) {
            /* Native playback advances the cursor immediately after the last
             * sample of the old run, even if the next run is still empty. */
            i=(i-1)&1023;
            count=ram[INPUT_RUNS+2*i]&63;
        } else count-=remaining;
    }
    *index=i; *elapsed=count;
    return count!=0;
}

static void replay_clear(void) {
    history_used=history_head=0;
    replay_last=REPLAY_LIMIT;
    write_index=1024;
}

static void replay_record(const unsigned char *ram,unsigned slot,unsigned strength) {
    unsigned run,elapsed;
    if (!input_timeline(ram,0,&run,&elapsed)) return;
    struct ReplayEvent *e=&events[history_head];
    replay_track_writer(ram);
    *e=(struct ReplayEvent){write_sequence,(uint16_t)strength,(uint8_t)elapsed,
                             ram[SIM_TICK],ram[FOE_ID],(uint8_t)slot,ram[0x1d4ea2]};
    history_head=(history_head+1)&(REPLAY_LIMIT-1);
    if(history_used<REPLAY_LIMIT) ++history_used;
}

static unsigned replay_lookup(const unsigned char *ram,unsigned slot) {
    unsigned run,elapsed;
    if (!input_timeline(ram,1,&run,&elapsed) || write_index==1024) return 0;
    uint32_t sequence=write_sequence-((write_index-run)&1023u);
    for (unsigned j=0;j<history_used;++j) {
        const struct ReplayEvent *e=&events[(history_head-1-j)&(REPLAY_LIMIT-1)];
        if(e->run==sequence && e->elapsed==elapsed && e->tick==ram[SIM_TICK] &&
           e->foe==ram[FOE_ID] && e->fighter==ram[0x1d4ea2] && e->slot==slot) {
            unsigned idx=(history_head-1-j)&(REPLAY_LIMIT-1);
            if(replay_last==idx) return 0;
            replay_last=(uint16_t)idx;
            return e->strength;
        }
    }
    if(replay_last<REPLAY_LIMIT && events[replay_last].tick!=ram[SIM_TICK])
        replay_last=REPLAY_LIMIT;
    return 0;
}
#endif
