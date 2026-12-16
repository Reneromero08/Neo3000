// Exact late sign read. GPU dense-rank comparison and independent CPU additions.
#define _GNU_SOURCE
#include <vulkan/vulkan.h>
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define ENSURE(t) do {if (!(t)) {fprintf(stderr,"gate %d: %s\n",__LINE__,#t);exit(1);}}while(0)
#define VK(t) do {VkResult status_=(t);if(status_!=VK_SUCCESS){fprintf(stderr,"VkResult %d\n",status_);ENSURE(0);}}while(0)
#define ST(t) .sType=VK_STRUCTURE_TYPE_##t
enum { H=6561, N=21523360, F=8, K=16, ROWS=256, THREADS=6, BATCH=8 };
typedef __int128 Wide;
typedef uint32_t U;
typedef uint64_t L;
typedef struct {VkBuffer b; VkDeviceMemory m; void *p; VkDeviceSize size;} Buf;
typedef struct {Buf tape,table,live,io,oncard; VkDescriptorSet set;} Slot;
static VkInstance instance;
static VkPhysicalDevice physical;
static VkPhysicalDeviceMemoryProperties memory;
static VkDevice dev;
static VkQueue queue;
static VkCommandPool pool;
static VkCommandBuffer cmd;
static VkFence fence;
static VkPipeline pipeline;
static VkShaderModule shader;
static VkDescriptorSetLayout layout;
static VkDescriptorPool descriptors;
static VkPipelineLayout pl;
static VkQueryPool timers;
static Slot slots[K];
static U family,valid_bits,local_heap=UINT32_MAX;
static double ns_tick,compute_ns,transfer_ns;
static L device_bytes,host_bytes,first_free,min_budget=UINT64_MAX;
static const L word_bytes=(L)N*sizeof(U);
static double now(void) {
    struct timespec t;
    ENSURE(!clock_gettime(CLOCK_MONOTONIC,&t));
    return t.tv_sec+1.e-9*t.tv_nsec;
}
static long sensor(int index) {
    char name[120]; long t;
    snprintf(name,sizeof name,"/sys/class/hwmon/hwmon%d/temp1_input",index);
    FILE *f=fopen(name,"r");
    ENSURE(f && fscanf(f,"%ld",&t)==1 && t>0);
    fclose(f);
    return t;
}
static long hottest[2];
static void room(void) {
    FILE *f=fopen("/proc/meminfo","r");
    long n=0;
    char s[256];
    ENSURE(f);
    while(fgets(s,sizeof s,f)) if(sscanf(s,"MemAvailable: %ld",&n)==1) break;
    fclose(f);
    ENSURE(n>7L*1024*1024);
    for(int i=0;i<2;i++) {
        long t=sensor(i);
        ENSURE(t<(i ? 81000 : 67000));
        if(t>hottest[i]) hottest[i]=t;
    }
}
static L budget(void) {
    VkPhysicalDeviceMemoryBudgetPropertiesEXT b={ST(PHYSICAL_DEVICE_MEMORY_BUDGET_PROPERTIES_EXT)};
    VkPhysicalDeviceMemoryProperties2 x={ST(PHYSICAL_DEVICE_MEMORY_PROPERTIES_2),.pNext=&b};
    vkGetPhysicalDeviceMemoryProperties2(physical,&x);
    L cap=b.heapBudget[local_heap],used=b.heapUsage[local_heap];
    ENSURE(cap>used);
    if(min_budget>cap-used) min_budget=cap-used;
    return cap-used;
}
static Buf buf(L size,int local) {
    Buf b={.size=size};
    VkBufferCreateInfo create={ST(BUFFER_CREATE_INFO),.size=size,
        .usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT,
        .sharingMode=VK_SHARING_MODE_EXCLUSIVE};
    VK(vkCreateBuffer(dev,&create,NULL,&b.b));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(dev,b.b,&req);
    U want=local ? VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT :
                   VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    U i=0;
    for(;i<memory.memoryTypeCount;i++) {
        VkMemoryType t=memory.memoryTypes[i];
        if((req.memoryTypeBits&(1u<<i)) && (t.propertyFlags&want)==want &&
           (local ? t.heapIndex==local_heap :
                     !(memory.memoryHeaps[t.heapIndex].flags&VK_MEMORY_HEAP_DEVICE_LOCAL_BIT))) break;
    }
    ENSURE(i<memory.memoryTypeCount);
    VkMemoryAllocateInfo a={ST(MEMORY_ALLOCATE_INFO),.allocationSize=req.size,.memoryTypeIndex=i};
    VK(vkAllocateMemory(dev,&a,NULL,&b.m));
    VK(vkBindBufferMemory(dev,b.b,b.m,0));
    if(local) device_bytes+=req.size;
    else {
        host_bytes+=req.size;
        VK(vkMapMemory(dev,b.m,0,VK_WHOLE_SIZE,0,&b.p));
    }
    return b;
}
static void release(Buf *b) {
    if(b->p) vkUnmapMemory(dev,b->m);
    vkDestroyBuffer(dev,b->b,NULL);
    vkFreeMemory(dev,b->m,NULL);
}
static void setup(const char *spv,int count) {
    VkApplicationInfo app={ST(APPLICATION_INFO),.pApplicationName="NEO175",.apiVersion=VK_API_VERSION_1_1};
    VkInstanceCreateInfo ci={ST(INSTANCE_CREATE_INFO),.pApplicationInfo=&app};
    VK(vkCreateInstance(&ci,NULL,&instance));
    U n=1;
    VK(vkEnumeratePhysicalDevices(instance,&n,&physical));
    VkPhysicalDeviceProperties p;
    vkGetPhysicalDeviceProperties(physical,&p);
    fprintf(stderr,"compute %s, limit %u\n",p.deviceName,p.limits.maxStorageBufferRange);
    ENSURE(n==1 && p.vendorID==0x10de && p.deviceID==0x1c81 &&
           p.deviceType==VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU &&
           strstr(p.deviceName,"GTX 1050") && strstr(p.deviceName,"NVK") &&
           p.limits.maxStorageBufferRange>=word_bytes);
    ns_tick=p.limits.timestampPeriod;
    vkGetPhysicalDeviceMemoryProperties(physical,&memory);
    for(U i=0;i<memory.memoryHeapCount;i++) {
        VkMemoryHeap heap=memory.memoryHeaps[i];
        fprintf(stderr,"heap %u flags %u bytes %lu\n",i,heap.flags,(L)heap.size);
        if((heap.flags&VK_MEMORY_HEAP_DEVICE_LOCAL_BIT) &&
            (local_heap==UINT32_MAX || heap.size>memory.memoryHeaps[local_heap].size))
            local_heap=i;
    }
    ENSURE(local_heap!=UINT32_MAX);
    first_free=budget();
    fprintf(stderr,"local heap %u free %lu\n",local_heap,first_free);
    ENSURE(first_free>count*(word_bytes+2*H*F*sizeof(U))+(384ULL<<20));
    VkQueueFamilyProperties q[32];
    n=32;
    vkGetPhysicalDeviceQueueFamilyProperties(physical,&n,q);
    for(family=0;family<n;family++)
        if((q[family].queueFlags&VK_QUEUE_COMPUTE_BIT) && q[family].timestampValidBits) break;
    ENSURE(family<n);
    valid_bits=q[family].timestampValidBits;
    const float priority=.5f;
    VkDeviceQueueCreateInfo qc={ST(DEVICE_QUEUE_CREATE_INFO),.queueFamilyIndex=family,.queueCount=1,
                                .pQueuePriorities=&priority};
    const char *ext=VK_EXT_MEMORY_BUDGET_EXTENSION_NAME;
    VkDeviceCreateInfo dc={ST(DEVICE_CREATE_INFO),.pQueueCreateInfos=&qc,.queueCreateInfoCount=1,
                           .enabledExtensionCount=1,.ppEnabledExtensionNames=&ext};
    VK(vkCreateDevice(physical,&dc,NULL,&dev));
    vkGetDeviceQueue(dev,family,0,&queue);
    VkCommandPoolCreateInfo pc={ST(COMMAND_POOL_CREATE_INFO),.queueFamilyIndex=family,
                                .flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT};
    VK(vkCreateCommandPool(dev,&pc,NULL,&pool));
    VkCommandBufferAllocateInfo ca={ST(COMMAND_BUFFER_ALLOCATE_INFO),.commandPool=pool,.commandBufferCount=1};
    VK(vkAllocateCommandBuffers(dev,&ca,&cmd));
    VkFenceCreateInfo fi={ST(FENCE_CREATE_INFO)};
    VK(vkCreateFence(dev,&fi,NULL,&fence));
    VkQueryPoolCreateInfo qi={ST(QUERY_POOL_CREATE_INFO),.queryType=VK_QUERY_TYPE_TIMESTAMP,.queryCount=6};
    VK(vkCreateQueryPool(dev,&qi,NULL,&timers));
    VkDescriptorSetLayoutBinding bindings[2]={{0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT,NULL},
                                             {1,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT,NULL}};
    VkDescriptorSetLayoutCreateInfo di={ST(DESCRIPTOR_SET_LAYOUT_CREATE_INFO),.bindingCount=2,.pBindings=bindings};
    VK(vkCreateDescriptorSetLayout(dev,&di,NULL,&layout));
    VkPushConstantRange push={VK_SHADER_STAGE_COMPUTE_BIT,0,16};
    VkPipelineLayoutCreateInfo li={ST(PIPELINE_LAYOUT_CREATE_INFO),.setLayoutCount=1,.pSetLayouts=&layout,
        .pushConstantRangeCount=1,.pPushConstantRanges=&push};
    VK(vkCreatePipelineLayout(dev,&li,NULL,&pl));
    FILE *file=fopen(spv,"rb");
    U code[8192];
    ENSURE(file);
    size_t len=fread(code,1,sizeof code,file);
    ENSURE(feof(file) && len>0 && !(len%4));
    fclose(file);
    VkShaderModuleCreateInfo mi={ST(SHADER_MODULE_CREATE_INFO),.codeSize=len,.pCode=code};
    VK(vkCreateShaderModule(dev,&mi,NULL,&shader));
    VkComputePipelineCreateInfo cp={ST(COMPUTE_PIPELINE_CREATE_INFO),.layout=pl,
        .stage={ST(PIPELINE_SHADER_STAGE_CREATE_INFO),.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=shader,.pName="main"}};
    VK(vkCreateComputePipelines(dev,VK_NULL_HANDLE,1,&cp,NULL,&pipeline));
    VkDescriptorPoolSize ps={VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,2*K};
    VkDescriptorPoolCreateInfo pi={ST(DESCRIPTOR_POOL_CREATE_INFO),.maxSets=K,.poolSizeCount=1,.pPoolSizes=&ps};
    VK(vkCreateDescriptorPool(dev,&pi,NULL,&descriptors));
    for(int i=0;i<count;i++) {
        Slot *s=&slots[i];
        s->tape=buf(word_bytes,1);
        s->table=buf(2*H*F*sizeof(U),0);
        s->oncard=buf(s->table.size,1);
        s->live=buf(word_bytes,0);
        s->io=buf(word_bytes,0);
        VkDescriptorSetAllocateInfo da={ST(DESCRIPTOR_SET_ALLOCATE_INFO),.descriptorPool=descriptors,
                                        .descriptorSetCount=1,.pSetLayouts=&layout};
        VK(vkAllocateDescriptorSets(dev,&da,&s->set));
        for(int j=0;j<2;j++) {
            Buf b=j?s->oncard:s->tape;
            VkDescriptorBufferInfo bi={b.b,0,b.size};
            VkWriteDescriptorSet w={ST(WRITE_DESCRIPTOR_SET),.dstSet=s->set,.dstBinding=j,
                .descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.pBufferInfo=&bi};
            vkUpdateDescriptorSets(dev,1,&w,0,NULL);
        }
        room();
    }
    ENSURE(budget()>256ULL<<20);
}

static void barrier(void) {
    VkMemoryBarrier b={ST(MEMORY_BARRIER),
        .srcAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT,
        .dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT};
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
                         0,1,&b,0,NULL,0,NULL);
}
static void stamp(U i) {
    barrier();
    vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,timers,i);
}
static void launch(int id,int fault,U pass) {
    Slot *s=&slots[id];
    VkCommandBufferBeginInfo b={ST(COMMAND_BUFFER_BEGIN_INFO),.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    VK(vkResetCommandBuffer(cmd,0));
    VK(vkBeginCommandBuffer(cmd,&b));
    vkCmdResetQueryPool(cmd,timers,0,4);
    vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
    vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&s->set,0,NULL);
    VkBufferCopy copy={0,0,word_bytes};
    stamp(0);
    if(!pass) {
        VkBufferCopy up={0,0,s->table.size};
        vkCmdCopyBuffer(cmd,s->table.b,s->oncard.b,1,&up);
        vkCmdCopyBuffer(cmd,s->io.b,s->tape.b,1,&copy);
    }
    {
        stamp(1);
        for(U start=0;start<N;start+=1u<<22) {
            U stop=start+(1u<<22);
            if(stop>N) stop=N;
            U data[4]={start,stop,fault==1,fault==2 || (fault==3 && pass)};
            vkCmdPushConstants(cmd,pl,VK_SHADER_STAGE_COMPUTE_BIT,0,16,data);
            vkCmdDispatch(cmd,(stop-start+255)/256,1,1);
        }
        stamp(2);
        vkCmdCopyBuffer(cmd,s->tape.b,pass?s->io.b:s->live.b,1,&copy);
    }
    stamp(3);
    VK(vkEndCommandBuffer(cmd));
    VkSubmitInfo sub={ST(SUBMIT_INFO),.commandBufferCount=1,.pCommandBuffers=&cmd};
    VK(vkResetFences(dev,1,&fence));
    VK(vkQueueSubmit(queue,1,&sub,fence));
}
static void complete(void) {
    VK(vkWaitForFences(dev,1,&fence,VK_TRUE,15000000000ULL));
    L times[4];
    VK(vkGetQueryPoolResults(dev,timers,0,4,sizeof times,times,sizeof(L),
                             VK_QUERY_RESULT_64_BIT|VK_QUERY_RESULT_WAIT_BIT));
    for(U i=1;i<4;i++) {
        L ticks=(times[i]-times[i-1])&(UINT64_MAX>>(64-valid_bits));
        *(i%2 ? &transfer_ns : &compute_ns)+=ns_tick*ticks;
    }
    room();
    ENSURE(budget()>(256ULL<<20));
}
static void shutdown_device(int count) {
    VK(vkDeviceWaitIdle(dev));
    vkDestroyCommandPool(dev,pool,NULL);
    vkDestroyDescriptorPool(dev,descriptors,NULL);
    for(int i=0;i<count;i++) {
        release(&slots[i].io); release(&slots[i].live);
        release(&slots[i].table); release(&slots[i].tape); release(&slots[i].oncard);
    }
    vkDestroyPipeline(dev,pipeline,NULL);
    vkDestroyShaderModule(dev,shader,NULL);
    vkDestroyPipelineLayout(dev,pl,NULL);
    vkDestroyDescriptorSetLayout(dev,layout,NULL);
    vkDestroyQueryPool(dev,timers,NULL);
    vkDestroyFence(dev,fence,NULL);
    vkDestroyDevice(dev,NULL);
    vkDestroyInstance(instance,NULL);
}

typedef struct {Wide sum; U order;} Entry;
typedef struct {Wide x[F+1][16];} Row;
typedef struct {L half[F],ties[F+1],bad,restored,checks;} Result;
static Row rows[ROWS];
static Result counts[ROWS];
static uint16_t *answers;
static U owner(U row,U i) {
    U x=(i+1)^(0x9e3779b9u*(row+1));
    x^=x>>16; x*=0x7feb352du; x^=x>>15; x*=0x846ca68bu;
    return x^(x>>16);
}
static int compare(const void *a,const void *b) {
    Wide x=((const Entry*)a)->sum, y=((const Entry*)b)->sum;
    return (x>y)-(x<y);
}
static void prepare(int r,int id) {
    Row *v=&rows[r];
    Slot *s=&slots[id];
    U *dest=s->table.p;
    Entry terms[2*H];
    for(int j=0;j<F;j++) {
        for(int i=0;i<2*H;i++) {
            int digits=i%H;
            Wide sum=0;
            for(int d=0;d<8;d++,digits/=3)
                sum+=(digits%3-1)*v->x[j][(i>=H?8:0)+d];
            terms[i]=(Entry){i>=H?-sum:sum,i};
        }
        qsort(terms,2*H,sizeof(Entry),compare);
        U rank=0;
        for(int i=0;i<2*H;i++) {
            if(i && terms[i].sum!=terms[i-1].sum) ++rank;
            dest[terms[i].order*F+j]=rank;
        }
    }
    U *io=s->io.p;
    for(U i=0;i<N;i++) io[i]=owner(r,i);
}
// The second implementation builds each half by tensoring with [-1,0,+1].
// It never receives ranks, shader offsets or device intermediates.
typedef Wide Panel[H][F+1];
static void expand(Panel a,Row *v,int begin) {
    memset(a[0],0,sizeof a[0]);
    for(int d=0,len=1;d<8;d++,len*=3) {
        for(int i=0;i<len;i++) for(int j=0;j<=F;j++) {
            Wide k=v->x[j][begin+d];
            a[i+len*2][j]=a[i][j]+k;
            a[i+len][j]=a[i][j];
            a[i][j]-=k;
        }
    }
}
static uint8_t *truth;
static inline U signum(Wide x) {return (U)(x>0)+2u*(U)(x<0);}
static void baseline(int r) {
    Panel a,b;
    expand(a,&rows[r],0); expand(b,&rows[r],8);
    uint16_t *restrict code=answers+(L)r*N;
    uint8_t *restrict y=truth+(L)r*N;
    for(U hi=0,off=0;off<N;hi++,off+=H) {
        U limit=off+H<N?H:N-off;
        for(U lo=0;lo<limit;lo++) {
            U c=0;
            for(int j=0;j<F;j++) c|=signum(a[lo][j]+b[hi][j])<<(2*j);
            code[off+lo]=(uint16_t)c;
            y[off+lo]=signum(a[lo][F]+b[hi][F]);
        }
    }
}
static void verify(int r,int id) {
    Slot *s=&slots[id];
    const U *restrict live=s->live.p;
    const U *restrict ret=s->io.p;
    const uint16_t *restrict expected=answers+(L)r*N;
    const uint8_t *restrict y=truth+(L)r*N;
    Result res={0};
    for(U i=0;i<N;i++) {
        U prior=owner(r,i);
        U code=live[i]^prior;
        U want=expected[i];
        res.restored+=ret[i]==prior;
        res.bad+=code!=(want|((want^65535u)<<16));
        U t=y[i];
        res.ties[F]+=t==0;
        for(int j=0;j<F;j++) {
            U z=(code>>(2*j))&3u;
            res.ties[j]+=z==0;
            res.half[j]+=(!z || !t)?1:2*(z==t);
        }
        res.checks+=code;
    }
    counts[r]=res;
}
typedef struct {int first,size,id,task;} Work;
static void *work(void *arg) {
    Work w=*(Work*)arg;
    cpu_set_t mask;
    CPU_ZERO(&mask); CPU_SET(w.id,&mask);
    ENSURE(!pthread_setaffinity_np(pthread_self(),sizeof mask,&mask));
    for(int i=w.id;i<w.size;i+=THREADS) {
        int r=w.first+i;
        if(w.task==0) prepare(r,i);
        if(w.task==1) baseline(r);
        if(w.task==2) verify(r,i);
    }
    return NULL;
}
static void group(int first,int size,int task,int fault) {
    pthread_t pool_ids[THREADS];
    Work w[THREADS];
    for(int j=0;j<THREADS;j++) {
        w[j]=(Work){first,size,j,task};
        ENSURE(!pthread_create(pool_ids+j,NULL,work,w+j));
    }
    if(task==1) {
        for(int pass=0;pass<2;pass++) for(int i=0;i<size;i++) {
            int id=pass?size-1-i:i;
            launch(id,fault,(U)pass);
            complete();
        }
    }
    for(int j=0;j<THREADS;j++) ENSURE(!pthread_join(pool_ids[j],NULL));
    room();
}
static void emit(Result *r) {
    printf("{\"bad_words\":%lu,\"restored\":%lu,\"check\":%lu,\"half\":[",r->bad,r->restored,r->checks);
    for(int k=0;k<F;k++) printf("%s%lu",k?",":"",r->half[k]);
    printf("],\"ties\":[");
    for(int k=0;k<=F;k++) printf("%s%lu",k?",":"",r->ties[k]);
    printf("]}");
}
static uint8_t available[ROWS];
static L totals[THREADS][6];
static void *across(void *arg) {
    int id=*(int*)arg;
    cpu_set_t mask;
    CPU_ZERO(&mask); CPU_SET(id,&mask);
    ENSURE(!pthread_setaffinity_np(pthread_self(),sizeof mask,&mask));
    L *total=totals[id];
    enum { CHUNK=2048 };
    for(U off=CHUNK*id;off<N;off+=CHUNK*THREADS) {
        U size=off+CHUNK>N?N-off:CHUNK;
        U agree[CHUNK]={0},pos[CHUNK]={0},neg[CHUNK]={0};
        for(int r=0;r<ROWS;r++) {
            const uint8_t *restrict y=truth+(L)r*N+off;
            const uint16_t *restrict z=answers+(L)r*N+off;
            for(U i=0;i<size;i++) {
                U t=y[i],u=(z[i]>>4)&3;
                pos[i]+=t==1;
                neg[i]+=t==2;
                agree[i]+=available[r]*((!t || !u)?1:2*(u==t));
            }
        }
        for(U i=0;i<size;i++) {
            U upper=ROWS+(pos[i]>neg[i]?pos[i]-neg[i]:neg[i]-pos[i]);
            total[0]+=upper;
            total[1]+=agree[i];
            total[2]+=agree[i]>upper;
            total[3]+=agree[i]==upper;
            total[4]+=agree[i]<upper;
            total[5]+=pos[i]+neg[i];
        }
    }
    return NULL;
}
static void crosscheck(void) {
    pthread_t kids[THREADS];
    int ids[THREADS];
    for(int i=0;i<THREADS;i++) {
        ids[i]=i;
        ENSURE(!pthread_create(kids+i,NULL,across,ids+i));
    }
    L sum[6]={0},actual=0,ties=0;
    for(int i=0;i<THREADS;i++) {
        ENSURE(!pthread_join(kids[i],NULL));
        for(int j=0;j<6;j++) sum[j]+=totals[i][j];
    }
    for(int i=0;i<ROWS;i++) {
        actual+=available[i]*counts[i].half[2];
        ties+=counts[i].ties[F];
    }
    ENSURE(sum[1]==actual && sum[2]+sum[3]+sum[4]==N && sum[5]+ties==(L)ROWS*N);
    printf("\"constant_half\":%lu,\"registered_half\":%lu,\"directions_wtl\":[%lu,%lu,%lu],",
           sum[0],sum[1],sum[2],sum[3],sum[4]);
    room();
}
static void load_rows(const char *file) {
    FILE *f=fopen(file,"rb");
    ENSURE(f && fread(rows,sizeof(Row),ROWS,f)==ROWS && fread(available,1,ROWS,f)==ROWS && fgetc(f)==EOF);
    fclose(f);
    for(int r=0;r<ROWS;r++) for(int k=0;k<=F;k++) {
        ENSURE(available[r]<=1);
        unsigned __int128 sum=0,limit=(unsigned __int128)1<<126;
        for(int i=0;i<16;i++) {
            Wide x=rows[r].x[k][i];
            unsigned __int128 m=x<0 ? -(unsigned __int128)x : (unsigned __int128)x;
            ENSURE(m<limit);
            sum+=m;
            ENSURE(sum<limit);
        }
    }
}
int main(int argc,char **argv) {
    ENSURE(argc==3);
    int fixture=strcmp(argv[2],"check")==0;
    int size=fixture?1:K;
    double t0=now();
    room();
    if(!fixture) load_rows(argv[2]);
    else for(int j=0;j<=F;j++) for(int i=0;i<16;i++)
        rows[0].x[j][i]=(Wide)(j*i-11)*(1LL<<56)+(j==0?0:i);
    L m=(fixture?1ULL:ROWS)*N;
    answers=malloc(m*sizeof *answers);
    truth=malloc(m*sizeof *truth);
    ENSURE(answers && truth);
    setup(argv[1],size);
    printf("{\"fixture\":%s,\"rows\":[",fixture?"true":"false");
    int groups=fixture?4:ROWS/K;
    L restored=0;
    for(int g=0;g<groups;g++) {
        int first=fixture?0:g*K, fault=fixture?g:0;
        for(int job=0;job<3;job++) group(first,size,job,fault);
        for(int j=0;j<size;j++) {
            Result *r=&counts[first+j];
            ENSURE(r->bad==(fault==1?N:fault==2?1:0));
            ENSURE(r->restored==(L)(N-(fault==3)));
            if(g || j) printf(",");
            emit(r);
            restored+=r->restored;
        }
        fprintf(stderr,"bank %d/%d verified, %.2f s, cpu %ld gpu %ld mC\n",
                g+1,groups,now()-t0,sensor(0),sensor(1));
    }
    shutdown_device(size);
    printf("],");
    if(!fixture) crosscheck();
    printf("\"restored\":%lu,\"device_bytes\":%lu,\"mapped_bytes\":%lu,\"reference_bytes\":%lu,",
           restored,device_bytes,host_bytes,3*m);
    printf("\"initial_free\":%lu,\"minimum_free\":%lu,\"cpu_mC\":%ld,\"gpu_mC\":%ld,",
           first_free,min_budget,hottest[0],hottest[1]);
    printf("\"gpu_dispatch_s\":%.9f,\"gpu_copy_s\":%.9f,\"elapsed_s\":%.9f}\n",
           compute_ns*1.e-9,transfer_ns*1.e-9,now()-t0);
    free(answers); free(truth);
    return 0;
}
