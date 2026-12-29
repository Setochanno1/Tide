/* Offline peer. No device file, no ioctl. Compiled against the Linux ABI. */
#include <linux/hidraw.h>
#include <sys/ioctl.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
static const unsigned char modes[3][6] = {
    {14,6,1,0,0,255}, {14,6,1,1,0,255}, {14,6,0,0,0,255}
};
int main(void) {
    unsigned state=0, frames=0;
    int pending=0;
    uint32_t req;
    unsigned char b[11];
    while (fread(&req,1,4,stdin)==4) {
        size_t n=_IOC_SIZE(req);
        if(n>sizeof b || n<1 || fread(b,1,n,stdin)!=n) return 2;
        if(pending) {
            if(req!=HIDIOCGFEATURE(4) || memcmp(b,"\004\0\0\0",4)) return 3;
            b[1]=1;
            pending=0;
        } else if(req==HIDIOCSFEATURE(6) && state<=2 && !memcmp(b,modes[state],6)) {
            state++;
            pending=state!=3;
        } else if(state==2 && req==HIDIOCSFEATURE(11) && b[0]==13 && b[1]==11) {
            frames++;
            pending=1;
        } else return 4;
        if(fwrite(b,1,n,stdout)!=n || fflush(stdout)) return 5;
    }
    return state==3 && frames && !pending ? 0 : 6;
}
