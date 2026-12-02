#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "sampler.h"

enum { LINE=384, MAX_GAP=300000, SKEW=5000, SESSION_CAPACITY_LIMIT=1048576 };
static const char ledger_header[]="orbisstats-ledger/1\n";
static const char *const kinds[]={"START","STOP","SUSPEND","RESUME","CLOCK_JUMP","PRIVATE","TICK"};
typedef struct { uint64_t id, seq, wall, mono, last_played, active, unknown;
    bool closed, paused, unknown_unbounded; Event close_event; char title[NAME]; } Session;
typedef struct { Session *sessions; size_t len, cap; char (*hidden)[NAME]; size_t hides, hcap;
    uint64_t open; off_t complete; bool torn; } Ledger;
typedef struct { uint64_t sessions, active, unknown, unbounded; } Totals;
enum { LEGACY_ROW_LIMIT=8192, LEGACY_RECORD_LIMIT=1024, LEGACY_FILE_LIMIT=1024*1024 };
typedef struct { char title[NAME]; uint64_t seconds; } LegacyRow;
typedef struct { LegacyRow *rows; size_t len, cap; uint64_t total; } Legacy;

static bool label(const char *s) {
    size_t i=0;
    for (; s[i]; ++i) {
        char c=s[i];
        if (i>=NAME-1 || !((c>='a'&&c<='z')||(c>='A'&&c<='Z')||
            (c>='0'&&c<='9')||c=='-'||c=='_'||c=='.')) return false;
    }
    return i>0;
}
static bool number(const char *s, uint64_t *n) {
    uint64_t v=0;
    if (!*s) return false;
    for (; *s; ++s) {
        if (*s<'0'||*s>'9'||v>(UINT64_MAX-(uint64_t)(*s-'0'))/10) return false;
        v=v*10+(uint64_t)(*s-'0');
    }
    *n=v; return true;
}
static bool sum(uint64_t *target, uint64_t value) {
    if (*target>UINT64_MAX-value) return false;
    *target+=value; return true;
}
/* Fingerprint is for torn/corrupt reads, not authenticity. FNV-1a, 32 bit. */
static uint32_t fingerprint(const char *str) {
    uint32_t hash=UINT32_C(2166136261);
    while (*str) { hash^=(unsigned char)*str++; hash*=UINT32_C(16777619); }
    return hash;
}
static int format_body(char *buf, size_t size, const Event *e) {
    return snprintf(buf,size,"%s %"PRIu64" %"PRIu64" %"PRIu64" %"PRIu64" %s",
        kinds[e->k],e->id,e->seq,e->wall,e->mono,e->title);
}
static bool parse_body(char *line, Event *e) {
    char *fields[6], *save=NULL, canonical[LINE], copy[LINE];
    size_t length=strlen(line);
    if (length>=sizeof copy) return false;
    memcpy(copy,line,length+1);
    for (size_t i=0;i<6;i++) {
        fields[i]=strtok_r(i?NULL:line," ",&save);
        if (!fields[i]) return false;
    }
    if (strtok_r(NULL," ",&save)) return false;
    *e=(Event){.k=INVALID};
    for (Kind k=START;k<INVALID;k++) if (!strcmp(fields[0],kinds[k])) e->k=k;
    if (e->k==INVALID||!number(fields[1],&e->id)||!number(fields[2],&e->seq)||
        !number(fields[3],&e->wall)||!number(fields[4],&e->mono)||!label(fields[5])) return false;
    strcpy(e->title,fields[5]);
    return format_body(canonical,sizeof canonical,e)>0&&!strcmp(canonical,copy);
}
static size_t hash_id(uint64_t x) {
    x^=x>>30; x*=UINT64_C(0xbf58476d1ce4e5b9);
    x^=x>>27; x*=UINT64_C(0x94d049bb133111eb);
    return (size_t)(x^(x>>31));
}
static Session *bucket(Session *table, size_t cap, uint64_t id) {
    size_t i=hash_id(id)&(cap-1);
    while (table[i].id&&table[i].id!=id) i=(i+1)&(cap-1);
    return &table[i];
}
static bool grow(Ledger *l) {
    if (l->cap&&l->len<l->cap/2) return true;
    if (l->cap>=SESSION_CAPACITY_LIMIT) return false;
    size_t cap=l->cap?l->cap*2:16;
    Session *table=calloc(cap,sizeof *table);
    if (!table) return false;
    for (size_t i=0;i<l->cap;i++) if (l->sessions[i].id)
        *bucket(table,cap,l->sessions[i].id)=l->sessions[i];
    free(l->sessions); l->sessions=table; l->cap=cap; return true;
}
static bool hidden(const Ledger *l, const char *title) {
    for (size_t i=0;i<l->hides;i++) if (!strcmp(l->hidden[i],title)) return true;
    return false;
}
static bool hide(Ledger *l, const char *title) {
    if (hidden(l,title)) return true;
    if (l->hides==l->hcap) {
        if (l->hcap>=4096) return false;
        size_t cap=l->hcap?l->hcap*2:16;
        void *arr=realloc(l->hidden,cap*sizeof *l->hidden);
        if (!arr) return false;
        l->hidden=arr; l->hcap=cap;
    }
    strcpy(l->hidden[l->hides++],title); return true;
}
static bool same_event(const Event *a, const Event *b) {
    return a->k==b->k&&a->id==b->id&&a->seq==b->seq&&a->wall==b->wall&&
        a->mono==b->mono&&!strcmp(a->title,b->title);
}
static bool apply(Ledger *l, const Event *e) {
    if (e->k==PRIVATE) return !e->id&&!e->seq&&!e->wall&&!e->mono&&strcmp(e->title,"-")&&hide(l,e->title);
    if (!e->id||!e->seq) return false;
    Session *s=l->cap?bucket(l->sessions,l->cap,e->id):NULL;
    if (e->k==START) {
        if (e->seq!=1||l->open||(s&&s->id)||!strcmp(e->title,"-")||!grow(l)) return false;
        s=bucket(l->sessions,l->cap,e->id);
        *s=(Session){.id=e->id,.seq=1,.wall=e->wall,.mono=e->mono,.last_played=e->wall};
        strcpy(s->title,e->title); l->open=e->id; l->len++; return true;
    }
    if (strcmp(e->title,"-")||!s||!s->id) return false;
    if (s->closed) return e->k==STOP&&same_event(e,&s->close_event);
    if (s->seq==UINT64_MAX||e->seq!=s->seq+1||l->open!=e->id) return false;
    if ((e->k==RESUME&&!s->paused)||(e->k==SUSPEND&&s->paused)) return false;
    bool mono_ok=s->mono&&e->mono&&e->mono>=s->mono, wall_ok=s->wall&&e->wall&&e->wall>=s->wall;
    uint64_t md=mono_ok?e->mono-s->mono:0, wd=wall_ok?e->wall-s->wall:0, gap=md>wd?md-wd:wd-md;
    bool trusted=e->k!=CLOCK_JUMP&&!s->paused&&e->k!=RESUME&&mono_ok&&wall_ok&&
        md<=MAX_GAP&&wd<=MAX_GAP&&gap<=SKEW;
    if (trusted) { if (!sum(&s->active,wd)) return false; }
    else if (e->k!=CLOCK_JUMP&&wall_ok&&mono_ok&&gap<=SKEW) {
        if (!sum(&s->unknown,wd)) return false;
    } else s->unknown_unbounded=true;
    s->seq=e->seq; s->wall=e->wall; s->mono=e->mono;
    if(e->k==SUSPEND) s->paused=true;
    if(e->k==RESUME) s->paused=false;
    if(e->k==STOP) { s->closed=true; s->close_event=*e; l->open=0; }
    return true;
}
static bool replay(FILE *file, Ledger *l) {
    char line[LINE], expected[9];
    if (!fgets(line,sizeof line,file)||strcmp(line,ledger_header)) return false;
    l->complete=ftello(file);
    if(l->complete<0) return false;
    for (;;) {
        size_t used=0;
        int ch;
        for (; (ch=fgetc(file))!='\n'&&ch!=EOF;) {
            if(ch==0||used>=sizeof line-1) return false;
            line[used++]=(char)ch;
        }
        if(ch==EOF) { l->torn=used>0; break; }
        line[used]=0;
        char *sep=strrchr(line,' ');
        if (!sep) return false;
        *sep++=0;
        (void)snprintf(expected,sizeof expected,"%08"PRIx32,fingerprint(line));
        Event e;
        if(strcmp(sep,expected)||!parse_body(line,&e)||!apply(l,&e)) return false;
        l->complete=ftello(file);
        if(l->complete<0) return false;
    }
    return !ferror(file);
}
static bool visible(const Ledger *l,const Session *s) { return s->id&&!hidden(l,s->title); }
static bool totals(const Ledger *l, Totals *t) {
    for (size_t i=0;i<l->cap;i++) {
        const Session *s=&l->sessions[i];
        if (!visible(l,s)) continue;
        if (!sum(&t->active,s->active)||!sum(&t->unknown,s->unknown)) return false;
        t->sessions++; t->unbounded+=s->unknown_unbounded||!s->closed;
    }
    return true;
}
static bool total_line(char *summary,size_t n,const Ledger *l) {
    Totals t={0};
    if (!totals(l,&t)) return false;
    int len=snprintf(summary,n,"sessions=%"PRIu64" active_ms=%"PRIu64" unknown_ms=%"PRIu64" unbounded_sessions=%"PRIu64"\n",
        t.sessions,t.active,t.unknown,t.unbounded);
    return len>0&&(size_t)len<n;
}
static int exclusive_output(const char *path) {
    return open(path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
}
static int title_order(const void *a,const void *b) {
    const Session *x=*(const Session *const *)a,*y=*(const Session *const *)b;
    int by_title=strcmp(x->title,y->title);
    if(by_title) return by_title;
    return (x->id>y->id)-(x->id<y->id);
}
/* orbisRPC's legacy format is title, arbitrary display-name field, and seconds.
 * We deliberately drop names, never infer a user, and never write source data. */
static bool load_legacy(const char *path,const Ledger *privacy,Legacy *legacy) {
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    struct stat st;
    if(fd<0) return false;
    if(fstat(fd,&st)<0||!S_ISREG(st.st_mode)||st.st_size>LEGACY_FILE_LIMIT) {close(fd);return false;}
    FILE *f=fdopen(fd,"r");
    if(!f){close(fd);return false;}
    bool ok=true;
    size_t read_bytes=0, entries=0;
    for(;;) {
        char line[LEGACY_RECORD_LIMIT];
        int c; size_t n=0;
        while((c=fgetc(f))!=EOF) {
            if(++read_bytes>LEGACY_FILE_LIMIT||c==0) {ok=false;break;}
            if(c=='\n') break;
            if(n>=sizeof line-1) {ok=false;break;}
            line[n++]=(char)c;
        }
        if(!ok||c==EOF){ok=ok&&!n&&!ferror(f);break;}
        if(++entries>LEGACY_ROW_LIMIT){ok=false;break;}
        line[n]=0;
        char *sep=strchr(line,' '), *end=strrchr(line,' ');
        uint64_t seconds;
        if(!sep||!end||end<=sep+1||!number(end+1,&seconds)||seconds==0){ok=false;break;}
        *sep=0;
        if(!label(line)||!strcmp(line,"-")){ok=false;break;}
        if(hidden(privacy,line)) continue;
        if(!sum(&legacy->total,seconds)){ok=false;break;}
        if(legacy->len==legacy->cap){
            size_t cap=legacy->cap?legacy->cap*2:32;
            LegacyRow *d=realloc(legacy->rows,cap*sizeof *d);
            if(!d){ok=false;break;}
            legacy->rows=d;legacy->cap=cap;
        }
        LegacyRow *row=&legacy->rows[legacy->len++];
        strcpy(row->title,line);row->seconds=seconds;
    }
    fclose(f); return ok;
}
static bool legacy_catalog(FILE *f,const Legacy *legacy) {
    if(fprintf(f,"<section><h2>Imported orbisRPC legacy counters</h2>"
        "<p>Observed totals above do not include these rows. The legacy format "
        "has no profile, timestamp or uncertainty metadata. This is not a "
        "GoldHEN import.</p><p>Imported rows: %zu; reported seconds: %"PRIu64"</p>"
        "<table><thead><tr><th>Title ID<th>Reported seconds</thead><tbody>\n",
        legacy->len,legacy->total)<0) return false;
    for(size_t i=0;i<legacy->len;i++)
        if(fprintf(f,"<tr><td>%s<td>%"PRIu64"\n",legacy->rows[i].title,
            legacy->rows[i].seconds)<0) return false;
    return fputs("</tbody></table></section>\n",f)!=EOF;
}
static bool catalog(FILE *f,const Ledger *l,const char *summary) {
    const Session **rows=malloc((l->len?l->len:1)*sizeof *rows);
    if(!rows) return false;
    size_t n=0;
    for(size_t i=0;i<l->cap;i++) if(visible(l,&l->sessions[i])) rows[n++]=&l->sessions[i];
    qsort(rows,n,sizeof *rows,title_order);
    bool ok=fprintf(f,"<!doctype html><meta charset=utf-8><title>orbisStats</title>"
        "<style>body{font:1rem system-ui;max-width:70rem;margin:auto;padding:1rem}"
        "th,td{text-align:left;padding:.4rem;border-bottom:1px solid #ccc}</style>"
        "<h1>Observed activity</h1><p>%s</p><table><thead><tr>"
        "<th>Title ID<th>Sessions<th>Last played (Unix ms)<th>Active (ms)<th>Unknown (ms)<th>Unbounded sessions"
        "</thead><tbody>\n",summary)>=0;
    for(size_t i=0;ok&&i<n;) {
        const Session *first=rows[i];
        uint64_t active=0,unknown=0,last=0,unbounded=0;
        size_t j=i;
        for(;j<n&&!strcmp(first->title,rows[j]->title);j++) {
            const Session *s=rows[j];
            if(!sum(&active,s->active)||!sum(&unknown,s->unknown)){ok=false;break;}
            if(s->last_played>last) last=s->last_played;
            unbounded+=s->unknown_unbounded||!s->closed;
        }
        ok=ok&&fprintf(f,"<tr><td>%s<td>%zu<td>%"PRIu64"<td>%"PRIu64"<td>%"PRIu64"<td>%"PRIu64"\n",
            first->title,j-i,last,active,unknown,unbounded)>=0;
        i=j;
    }
    ok=ok&&fputs("</tbody></table><h2>Session log</h2><table><thead><tr>"
        "<th>Title ID<th>Started (Unix ms)<th>Active (ms)<th>Unknown (ms)<th>State</thead><tbody>\n",f)!=EOF;
    /* Labels are restricted to ASCII letters, digits, dot, underscore and hyphen. */
    for(size_t i=0;ok&&i<n;i++) {
        const Session *s=rows[i];
        ok=fprintf(f,"<tr><td>%s<td>%"PRIu64"<td>%"PRIu64"<td>%"PRIu64"<td>%s\n",
            s->title,s->last_played,s->active,s->unknown,
            (!s->closed||s->unknown_unbounded)?"unknown interval":s->unknown?"uncertain duration":"closed")>=0;
    }
    free(rows); return ok&&fputs("</tbody></table>\n",f)!=EOF;
}
static int fail(const char *message) { fprintf(stderr,"orbisstats: %s\n",message); return 1;}
static bool suffix(char *out,size_t cap,const char *path,const char *end) {
    int n=snprintf(out,cap,"%s%s",path,end); return n>0&&(size_t)n<cap;
}
static bool snapshot(const char *path,const char *summary) {
    char dest[4096],tmp[4096];
    if(!suffix(dest,sizeof dest,path,".snapshot")||!suffix(tmp,sizeof tmp,path,".snapshot.XXXXXX")) return false;
    int fd=mkstemp(tmp);
    if(fd<0) return false;
    size_t len=strlen(summary);
    bool ok=write(fd,summary,len)==(ssize_t)len&&fsync(fd)==0;
    if(close(fd)!=0) ok=false;
    if(ok&&rename(tmp,dest)==0) return true;
    unlink(tmp); return false;
}
static int verify(const char *path,const char *summary,const Ledger *l) {
    char dst[4096], stored[LINE];
    if(!suffix(dst,sizeof dst,path,".snapshot")) return fail("path too long");
    int fd=open(dst,O_RDONLY|O_NOFOLLOW);
    if(fd<0&&errno!=ENOENT) return fail("cannot read snapshot");
    if(fd>=0) {
        FILE *file=fdopen(fd,"r");
        if(!file) { close(fd); return fail("cannot read snapshot"); }
        bool ok=fgets(stored,sizeof stored,file)&&!strcmp(stored,summary)&&fgetc(file)==EOF&&!ferror(file);
        fclose(file);
        if(!ok){ fputs(summary,stdout);return fail("derived snapshot diverges from ledger; use repair-cache");}
    }
    fputs(summary,stdout);
    if(l->torn) fputs("orbisstats: ignored a torn final record\n",stderr);
    return 0;
}
static bool write_all(int fd,const char *data,size_t len) {
    while(len) {
        ssize_t n=write(fd,data,len);
        if(n<0&&errno==EINTR) continue;
        if(n<=0) return false;
        data+=n; len-=(size_t)n;
    }
    return true;
}
static bool append_event(int fd,const Event *e) {
    char body[LINE], line[LINE];
    int b=format_body(body,sizeof body,e);
    if(b<0||(size_t)b>=sizeof body) return false;
    int n=snprintf(line,sizeof line,"%s %08"PRIx32"\n",body,fingerprint(body));
    return n>=0&&(size_t)n<sizeof line&&write_all(fd,line,(size_t)n);
}
static int record(int fd,const char *path,Ledger *l,Event *e) {
    char summary[LINE];
    if(e->k==STOP&&l->cap) {
        const Session *previous=bucket(l->sessions,l->cap,e->id);
        if(previous->id&&previous->closed&&same_event(e,&previous->close_event))
            return 0;
    }
    if(!apply(l,e)||!total_line(summary,sizeof summary,l)) return fail("invalid transition");
    if(l->torn&&ftruncate(fd,l->complete)<0) return fail("cannot rewind torn record");
    if(lseek(fd,0,SEEK_END)<0||!append_event(fd,e)||fsync(fd)<0)
        return fail("ledger append failed; inspect before retry");
    if(!snapshot(path,summary))
        fprintf(stderr,"orbisstats: committed; snapshot refresh failed, run repair-cache\n");
    return 0;
}
/* A foreground trace is one authorized profile and one monotonic clock
 * domain. Build a private sibling, validate every transition using the real
 * ledger model, and publish the completed inode exclusively. */
enum { TRACE_MAX_ROWS=250000, TRACE_MAX_GAP_MS=6000 };
static int trace_line(FILE *input,char *line,size_t cap) {
    size_t n=0;
    for(;;) {
        int c=fgetc(input);
        if(c==EOF) return (n||ferror(input))?-1:0;
        if(c=='\n'){line[n]=0;return 1;}
        if(c==0||n==cap-1) return -1;
        line[n++]=(char)c;
    }
}
static bool trace_parse(char *line,Observation *o) {
    char *fields[4];
    fields[0]=line;
    for(size_t i=1;i<4;i++){
        char *sep=strchr(fields[i-1],'\t');
        if(!sep) return false;
        *sep=0;fields[i]=sep+1;
    }
    const char *const names[]={"TITLE","IDLE","UNKNOWN","SUSPENDED","GUEST"};
    size_t k=0;
    while(k<sizeof names/sizeof names[0]&&strcmp(fields[2],names[k])) k++;
    if(k==sizeof names/sizeof names[0]||!number(fields[0],&o->wall)||
       !number(fields[1],&o->mono)||!o->mono) return false;
    o->k=(ObsKind)k;o->generation=o->k==OBS_GUEST?0:1;o->title=NULL;
    if(o->k==OBS_TITLE) {
        if(!label(fields[3])||!strcmp(fields[3],"-")) return false;
        o->title=fields[3];
    } else if(strcmp(fields[3],"-")) return false;
    return true;
}
static bool trace_store(int out,Ledger *ledger,const SampleBatch *batch) {
    for(size_t i=0;i<batch->count;i++)
        if(batch->generations[i]!=1||!apply(ledger,&batch->events[i])||
           !append_event(out,&batch->events[i])) return false;
    return true;
}
static bool trace_observe(int out,Ledger *ledger,Sampler *state,const Observation *obs) {
    SampleBatch batch;
    Sampler next;
    if(!sampler_step(state,obs,&next,&batch)||!trace_store(out,ledger,&batch)) return false;
    *state=next;
    return true;
}
static int ingest(const char *source,const char *target) {
    bool pipe_in=!strcmp(source,"-");
    FILE *input=stdin;
    if(!pipe_in) {
        struct stat st;
        int fd=open(source,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
        if(fd<0) return fail("cannot open trace");
        if(fstat(fd,&st)<0||!S_ISREG(st.st_mode)||!(input=fdopen(fd,"r"))){
            close(fd);return fail("trace is not a readable regular file");
        }
    }
    char temp[4096], line[LINE], summary[LINE];
    int out=suffix(temp,sizeof temp,target,".ingest.XXXXXX")?mkstemp(temp):-1;
    if(out<0){if(!pipe_in) fclose(input);return fail("cannot stage new ledger");}
    bool ok=trace_line(input,line,sizeof line)==1&&!strcmp(line,"orbisstats-trace/1")&&
        write_all(out,ledger_header,sizeof ledger_header-1);
    Ledger ledger={0};
    Sampler state=sampler_init(1);
    size_t rows=0;
    uint64_t wall=0,mono=0;
    while(ok) {
        int read_result=trace_line(input,line,sizeof line);
        if(read_result==0) break;
        Observation o;
        rows++;
        if(read_result<0||rows>TRACE_MAX_ROWS||!trace_parse(line,&o)||o.mono<=mono) {
            ok=false;break;
        }
        if(mono&&o.k!=OBS_GUEST) {
            uint64_t md=o.mono-mono,wd=o.wall>=wall?o.wall-wall:0;
            uint64_t drift=md>wd?md-wd:wd-md;
            if(md>TRACE_MAX_GAP_MS||!wall||!o.wall||o.wall<wall||drift>SKEW){
                const Observation gap={.k=OBS_UNKNOWN,.generation=1,.wall=wall,.mono=mono};
                ok=trace_observe(out,&ledger,&state,&gap);
            }
        }
        if(ok) ok=trace_observe(out,&ledger,&state,&o);
        wall=o.wall;mono=o.mono;
    }
    if(!pipe_in&&fclose(input)!=0) ok=false;
    SampleBatch finish;
    ok=ok&&rows>0&&sampler_finish(&state,&finish)&&trace_store(out,&ledger,&finish)&&
        !ledger.open&&total_line(summary,sizeof summary,&ledger)&&fsync(out)==0;
    if(close(out)!=0) ok=false;
    int status=1;
    if(!ok) {
        fprintf(stderr,"orbisstats: trace rejected near line %zu; no ledger published\n",rows+1);
    } else if(link(temp,target)!=0) status=fail("cannot publish new ledger (destination must not exist)");
    else {fputs(summary,stdout); status=0;}
    unlink(temp);
    free(ledger.sessions); free(ledger.hidden);
    return status;
}
int main(int argc,char **argv) {
    const char *usage="usage: orbisstats ingest <trace-or-dash> <new-ledger> | init <ledger> | verify <ledger> | export <ledger> <html> | repair-cache <ledger> | recover <ledger> | import-legacy <ledger> <legacy-log> <html> --own-profile | record <ledger> <profile> <kind> <id> <seq> <wall-ms> <mono-ms> <title-or-dash>";
    if(argc<3) return fail(usage);
    const char *cmd=argv[1],*path=argv[2];
    bool importing=!strcmp(cmd,"import-legacy"), write_record=!strcmp(cmd,"record"), repair=!strcmp(cmd,"repair-cache"), recover=!strcmp(cmd,"recover"), check=!strcmp(cmd,"verify"), export_view=!strcmp(cmd,"export");
    if(argc==4&&!strcmp(cmd,"ingest")) return ingest(path,argv[3]);
    if(argc==3&&!strcmp(cmd,"init")) {
        int fd=exclusive_output(path);
        if(fd<0) return fail("cannot exclusively create ledger");
        bool ok=write_all(fd,ledger_header,sizeof ledger_header-1)&&fsync(fd)==0;
        if (close(fd)<0) ok=false;
        return ok?0:fail("cannot initialize ledger");
    }
    if(!(importing&&argc==6&&!strcmp(argv[5],"--own-profile"))&&!(write_record&&argc==10)&&!(export_view&&argc==4)&&!((check||repair||recover)&&argc==3)) return fail(usage);
    Event e;
    if(write_record) {
        if(!strcmp(argv[3],"guest")||!strcmp(argv[3],"unknown")) return 0;
        if(strcmp(argv[3],"local")) return fail("host model supports one explicit local profile");
        char body[LINE];
        int n=snprintf(body,sizeof body,"%s %s %s %s %s %s",argv[4],argv[5],argv[6],argv[7],argv[8],argv[9]);
        if(n<0||(size_t)n>=sizeof body||!parse_body(body,&e)) return fail("invalid record");
    }
    int fd=open(path,(write_record||repair||recover?O_RDWR:O_RDONLY)|O_NOFOLLOW|O_NONBLOCK);
    struct stat st;
    if(fd<0) return fail("cannot open ledger");
    if(fstat(fd,&st)<0||!S_ISREG(st.st_mode)) {close(fd);return fail("ledger is not a regular file");}
    const struct flock lock={.l_type=(write_record||repair||recover)?F_WRLCK:F_RDLCK,.l_whence=SEEK_SET};
    if(fcntl(fd,F_SETLK,&lock)<0) {close(fd);return fail("ledger busy");}
    FILE *f=fdopen(fd,write_record||repair||recover?"r+":"r");
    if(!f) {close(fd);return fail("cannot read ledger");}
    Ledger l={0};
    int status=1;
    char summary[LINE];
    if(!replay(f,&l)||!total_line(summary,sizeof summary,&l)) status=fail("corrupt ledger or host model resource limit");
    else if(recover&&!l.open) status=snapshot(path,summary)?0:fail("cannot refresh snapshot");
    else if(write_record||recover) {
        if(recover) {
            const Session *last=bucket(l.sessions,l.cap,l.open);
            e=(Event){.k=STOP,.id=l.open,.seq=last->seq+1,.title="-"};
        }
        if(fseeko(f,l.complete,SEEK_SET)!=0) status=fail("cannot seek ledger");
        else status=record(fd,path,&l,&e);
    } else if(check) status=verify(path,summary,&l);
    else if(repair) status=snapshot(path,summary)?0:fail("cannot refresh snapshot");
    else if(export_view||importing) {
        Legacy legacy={0};
        bool valid=!importing||load_legacy(argv[3],&l,&legacy);
        int out=valid?exclusive_output(argv[importing?4:3]):-1;
        if(!valid) status=fail("invalid or unreadable orbisRPC legacy file");
        else if(out<0) status=fail("cannot exclusively create report");
        else {
            FILE *o=fdopen(out,"w");
            if(!o) { close(out); status=fail("cannot write report"); }
            else {
                bool ok=catalog(o,&l,summary)&&(!importing||legacy_catalog(o,&legacy));
                if(fclose(o)!=0) ok=false;
                status=ok?0:fail("cannot write report");
            }
        }
        free(legacy.rows);
    }
    fclose(f);free(l.sessions);free(l.hidden);
    return status;
}
