/* Host copies of CWM surfaces. Legacy op 131 also fills guest RAM.
 * Op 139 keeps a full-screen compositor surface here until owner removal.
 * UINT64_MAX pins that slot. If none is available, request op 131. */
static struct NativeFrame {
    uint32_t id, width, height, owner;
    uint64_t used;
    unsigned char *pixels;
} native_frames[16];
static uint64_t native_frame_clock;

static int native_frame_store_mode(uint32_t id, uint32_t width, uint32_t height,
                               unsigned char *pixels, int pin)
{
    struct NativeFrame *slot=NULL;
    for(unsigned i=0;i<16;i++){
        struct NativeFrame *f=&native_frames[i];
        if(f->pixels&&f->id==id){slot=f;break;}
        if(f->used!=UINT64_MAX && (!slot||f->used<slot->used))slot=f;
    }
    if(!slot)return 0;
    free(slot->pixels);
    *slot=(struct NativeFrame){id,width,height,current_pid,pin?UINT64_MAX:++native_frame_clock,pixels};
    return 1;
}

static void native_frame_store(uint32_t id,uint32_t width,uint32_t height,unsigned char *pixels)
{
    if(!native_frame_store_mode(id,width,height,pixels,0))free(pixels);
}

static uint32_t native_frame_upload(uint32_t id,uint32_t width,uint32_t height)
{
    for(unsigned i=0;i<16;i++){
        struct NativeFrame *f=&native_frames[i];
        if(f->pixels&&f->id==id&&f->width==width&&f->height==height){
            GLint alignment;
            glGetIntegerv(GL_UNPACK_ALIGNMENT,&alignment);
            glPixelStorei(GL_UNPACK_ALIGNMENT,1);
            glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA,width,height,0,
                         GL_RGBA,GL_UNSIGNED_BYTE,f->pixels);
            glPixelStorei(GL_UNPACK_ALIGNMENT,alignment);
            if(f->used!=UINT64_MAX)f->used=++native_frame_clock;
            return 1;
        }
    }
    return 0;
}

static void native_frame_remove(uint32_t id)
{
    for(unsigned i=0;i<16;i++){
        struct NativeFrame *f=&native_frames[i];
        if(f->pixels&&f->id==id&&f->owner==current_pid){
            free(f->pixels);memset(f,0,sizeof(*f));
        }
    }
}
