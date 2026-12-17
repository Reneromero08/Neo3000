// Pack toward lower addresses. Every chunk is either strictly smaller
// or verbatim. Reverse expansion never overwrites an unread predecessor.
#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <zlib.h>

struct Parking {
    static constexpr size_t page = 65536;
    static constexpr size_t max_pages = 10000;
    alignas(64) uint8_t arena[512*1024];
    uint8_t lanes[page], buf[page];
    uint32_t lengths[max_pages];
    size_t used=0, peak=0, count=0, end=0;

    static void * alloc(void * p, unsigned n, unsigned s) {
        auto & a=*static_cast<Parking *>(p);
        const size_t bytes = (size_t(n)*s+63)&~size_t(63);
        if (bytes > sizeof(a.arena)-a.used) return nullptr;
        auto * mem = a.arena+a.used;
        memset(mem,0,bytes);
        a.used+=bytes;
        a.peak=std::max(a.peak,a.used);
        return mem;
    }
    static void release(void *,void *) {}
    size_t encode(const uint8_t * src, size_t n) {
        if (n!=page) return n;
        for (size_t j=0;j<n;++j) lanes[(j%4)*(page/4)+j/4]=src[j];
        used=0;
        z_stream z{};
        z.opaque=this; z.zalloc=alloc; z.zfree=release;
        if (deflateInit(&z,1)!=Z_OK) throw std::runtime_error("deflate init");
        z.next_in=lanes; z.avail_in=n;
        z.next_out=buf; z.avail_out=n;
        int rc=deflate(&z,Z_FINISH);
        size_t length=rc==Z_STREAM_END ? z.total_out : n;
        deflateEnd(&z);
        return length;
    }
    void decode(uint8_t * dst, const uint8_t * src, size_t n, size_t length) {
        if (length==n) {memmove(dst,src,n);return;}
        used=0;
        z_stream z{};
        z.opaque=this; z.zalloc=alloc; z.zfree=release;
        if (inflateInit(&z)!=Z_OK) throw std::runtime_error("inflate init");
        z.next_in=const_cast<uint8_t *>(src); z.avail_in=length;
        z.next_out=lanes; z.avail_out=page;
        int rc=inflate(&z,Z_FINISH);
        bool valid=rc==Z_STREAM_END && z.total_out==n && z.total_in==length;
        inflateEnd(&z);
        if (!valid) throw std::runtime_error("invalid compressed page");
        for (size_t j=0;j<n;++j) dst[j]=lanes[(j%4)*(page/4)+j/4];
    }
    void append(uint8_t * base, size_t start, size_t size) {
        if (start<end || count+(size+page-1)/page>max_pages)
            throw std::runtime_error("range");
        for (size_t j=0;j<size;j+=page) {
            size_t n=std::min(page,size-j);
            size_t len=encode(base+start+j,n);
            memmove(base+end,len<n ? buf : base+start+j,len);
            lengths[count++]=len; end+=len;
        }
    }
    void restore(uint8_t * base,size_t size,size_t copies) {
        while(copies) {
            --copies;
            for (size_t j=(size+page-1)/page;j>0;--j) {
                size_t off=(j-1)*page, n=std::min(page,size-off);
                if (!count || !lengths[count-1] || lengths[count-1]>n || lengths[count-1]>end)
                    throw std::runtime_error("length");
                size_t length=lengths[--count];
                end-=length;
                decode(base+copies*size+off,base+end,n,length);
            }
        }
        if (end || count) throw std::runtime_error("incomplete restore");
    }
};
static_assert(sizeof(Parking)<1024*1024);
