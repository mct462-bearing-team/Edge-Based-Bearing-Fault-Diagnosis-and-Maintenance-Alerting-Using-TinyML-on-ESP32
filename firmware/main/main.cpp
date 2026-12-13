// Full V1 firmware, draft protocol v2. Device results originate only from TFLM.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "driver/uart.h"
#include "esp_app_desc.h"
#include "esp_chip_info.h"
#include "esp_event.h"
#include "esp_flash.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "mqtt_client.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "cJSON.h"
#include "features.h"
#include "model_runner.h"
#include "protocol.h"
#include "generated/build_identity.h"
#include "generated/raw_validation_windows.h"
#include "generated/golden_windows.h"

namespace {
constexpr const char* kPrefix="mct462/v2/";
constexpr const char* kControl="mct462/v2/control";
constexpr const char* kWindow="mct462/v2/window";
struct Work {int kind;size_t size;uint8_t bytes[mct::kPacketBytes];};
QueueHandle_t queue=nullptr;
SemaphoreHandle_t engine_lock=nullptr,serial_lock=nullptr;
esp_mqtt_client_handle_t client=nullptr;
volatile bool mqtt_online=false,wifi_online=false;
volatile int64_t forced_outage_until=0;
bool wifi_reconnect_due=false;
char board_id[40],firmware_sha[65],run_text[37]={0};
uint8_t run_uuid[16];
bool active=false,ended=false,have_last=false;
uint32_t expected=0,next_seq=0,accepted=0,rejected=0,incomplete=0,corrupted=0,duplicate=0,out_of_order=0,missing_final=0;
uint32_t last_skip=UINT32_MAX,queue_drops=0;
uint8_t last_packet[mct::kPacketBytes];
mct::Identity last_ids{};
mct::Prediction last_prediction{};
alignas(16) float sample_work[2048],feature_work[17];

void serial_json(cJSON* obj) {
    char* text=cJSON_PrintUnformatted(obj);
    if(text){xSemaphoreTake(serial_lock,portMAX_DELAY);std::printf("%s\n",text);std::fflush(stdout);xSemaphoreGive(serial_lock);cJSON_free(text);}
}
void publish(const char* suffix,cJSON* obj,bool retain=false) {
    if(!client||!mqtt_online)return;
    char topic[64];std::snprintf(topic,sizeof(topic),"%s%s",kPrefix,suffix);
    char* text=cJSON_PrintUnformatted(obj);
    if(text){esp_mqtt_client_enqueue(client,topic,text,0,1,retain,true);cJSON_free(text);}
}
void field(cJSON* obj,const char* key,const char* value){cJSON_AddStringToObject(obj,key,value);}
void number(cJSON* obj,const char* key,double value){cJSON_AddNumberToObject(obj,key,value);}
cJSON* object(){return cJSON_CreateObject();}
void run_field(cJSON* obj){if(active)field(obj,"run_id",run_text);else cJSON_AddNullToObject(obj,"run_id");}
void ids_fields(cJSON* obj,const mct::Identity& id){char r[37],w[37];mct::uuid_text(id.run,r);mct::uuid_text(id.window,w);field(obj,"run_id",r);field(obj,"window_id",w);number(obj,"seq",id.seq);}
void health() {
    cJSON* o=object();number(o,"schema_version",2);field(o,"execution","esp32");run_field(o);
    number(o,"next_seq",next_seq);number(o,"accepted_unique",accepted);number(o,"rejected",rejected);
    number(o,"incomplete",incomplete);number(o,"corrupted",corrupted);number(o,"duplicate",duplicate);
    number(o,"out_of_order",out_of_order);number(o,"missing_final",missing_final);number(o,"queue_drops",queue_drops);
    number(o,"free_heap",heap_caps_get_free_size(MALLOC_CAP_8BIT));number(o,"low_water_heap",heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT));
    number(o,"largest_free_block",heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));number(o,"arena_bytes",mct::kArenaBytes);
    publish("health",o);cJSON_Delete(o);
}
void presence(bool online) {
    cJSON* o=object();cJSON_AddBoolToObject(o,"online",online);field(o,"execution","esp32");field(o,"device_id",board_id);field(o,"firmware_sha",firmware_sha);field(o,"model_sha",MCT_MODEL_SHA);
    publish("status",o,true);cJSON_Delete(o);
}
void ack(const char* action,int64_t seq=-1) {
    cJSON* o=object();field(o,"action",action);run_field(o);
    if(seq>=0) { number(o,"seq",seq); }
    if(!std::strcmp(action,"START")) { field(o,"model_sha",MCT_MODEL_SHA); }
    publish("ack",o);cJSON_Delete(o);
}
void receipt(const mct::Identity& ids,bool ok,const char* reason,bool trusted=true) {
    cJSON* o=object();ids_fields(o,ids);cJSON_AddBoolToObject(o,"accepted",ok);field(o,"reason",reason);cJSON_AddBoolToObject(o,"ids_trusted",trusted);publish("receipt",o);cJSON_Delete(o);
}
void result(const mct::Identity& ids,const mct::Prediction& p) {
    cJSON* o=object();number(o,"schema_version",2);field(o,"execution","esp32");field(o,"variant","V1");field(o,"model_sha",MCT_MODEL_SHA);ids_fields(o,ids);
    number(o,"class_index",p.class_index);number(o,"confidence",p.confidence);number(o,"feature_us",p.feature_us);number(o,"normalize_us",p.normalize_us);number(o,"inference_us",p.inference_us);
    publish("result",o);cJSON_Delete(o);
}
const char* str(cJSON* o,const char* key){auto* v=cJSON_GetObjectItemCaseSensitive(o,key);return cJSON_IsString(v)?v->valuestring:nullptr;}
bool integer(cJSON* o,const char* key,uint32_t& value){auto* v=cJSON_GetObjectItemCaseSensitive(o,key);if(!cJSON_IsNumber(v)||!std::isfinite(v->valuedouble)||v->valuedouble<0||v->valuedouble>UINT32_MAX||std::floor(v->valuedouble)!=v->valuedouble)return false;value=uint32_t(v->valuedouble);return true;}
bool fields_unique(cJSON* o){for(auto* a=o->child;a;a=a->next){if(!a->string)return false;for(auto* b=a->next;b;b=b->next)if(b->string&&!std::strcmp(a->string,b->string))return false;}return true;}
void control(const uint8_t* data,size_t size) {
    if(size==0||size>1024)return;
    cJSON* o=cJSON_ParseWithLength(reinterpret_cast<const char*>(data),size);
    if(!cJSON_IsObject(o)||!fields_unique(o)){cJSON_Delete(o);return;}
    const char* action=str(o,"action");const char* rid=str(o,"run_id");uint8_t parsed[16];
    if(!action||!rid||!mct::uuid_parse(rid,parsed)){cJSON_Delete(o);return;}
    bool keys_ok=true;
    for(auto* k=o->child;k;k=k->next) {
        const bool common=!std::strcmp(k->string,"action")||!std::strcmp(k->string,"run_id");
        const bool start=!std::strcmp(action,"START")&&(!std::strcmp(k->string,"variant")||!std::strcmp(k->string,"model_sha")||!std::strcmp(k->string,"expected_count"));
        const bool skip=!std::strcmp(action,"SKIP")&&(!std::strcmp(k->string,"seq")||!std::strcmp(k->string,"reason"));
        if(!common&&!start&&!skip)keys_ok=false;
    }
    if(!keys_ok){cJSON_Delete(o);return;}
    if(!std::strcmp(action,"START")) {
        const char* variant=str(o,"variant");const char* hash=str(o,"model_sha");uint32_t n;
        if(!variant||std::strcmp(variant,"V1")||!hash||std::strcmp(hash,MCT_MODEL_SHA)||!integer(o,"expected_count",n)||n>100000){cJSON_Delete(o);return;}
        if(active&&!std::memcmp(parsed,run_uuid,16)){ack("START");cJSON_Delete(o);return;}
        if(active&&!ended){cJSON_Delete(o);return;}
        std::memcpy(run_uuid,parsed,16);mct::uuid_text(parsed,run_text);active=true;ended=false;have_last=false;
        expected=n;next_seq=accepted=rejected=incomplete=corrupted=duplicate=out_of_order=missing_final=0;last_skip=UINT32_MAX;
        ack("START");health();
    } else if(active&&!std::memcmp(parsed,run_uuid,16)) {
        if(!std::strcmp(action,"SKIP")) {
            uint32_t seq;
            if(integer(o,"seq",seq)&&!ended) {
                if(seq==last_skip)ack("SKIP",seq);
                else if(seq==next_seq&&seq<expected){last_skip=seq;++next_seq;ack("SKIP",seq);health();}
            }
        } else if(!std::strcmp(action,"END")){ended=true;missing_final=expected>accepted?expected-accepted:0;ack("END");health();}
    }
    cJSON_Delete(o);
}
void packet(const uint8_t* data,size_t size) {
    if(!active||ended){health();return;}
    mct::Identity id{};auto status=mct::decode(data,size,id,sample_work);
    if(status!=mct::PacketStatus::ok) {
        ++rejected;if(status==mct::PacketStatus::incomplete)++incomplete;else ++corrupted;
        if(mct::identity(data,size,id)&&!std::memcmp(id.run,run_uuid,16))receipt(id,false,status==mct::PacketStatus::incomplete?"incomplete":"corrupted",false);
        health();return;
    }
    if(std::memcmp(id.run,run_uuid,16)){++corrupted;++rejected;health();return;}
    if(have_last&&id.seq==last_ids.seq&&!std::memcmp(id.window,last_ids.window,16)) {
        if(std::memcmp(data,last_packet,mct::kPacketBytes)){++corrupted;++rejected;receipt(id,false,"id_content_mismatch");}
        else {++duplicate;receipt(id,true,"cached_duplicate");result(id,last_prediction);}
        health();return;
    }
    if(id.seq!=next_seq||id.seq>=expected){++out_of_order;++rejected;receipt(id,false,"out_of_order");health();return;}
    mct::Prediction p{};
    if(!mct::predict(sample_work,p)){++corrupted;++rejected;receipt(id,false,"processing_failed");health();return;}
    last_ids=id;last_prediction=p;std::memcpy(last_packet,data,mct::kPacketBytes);have_last=true;++next_seq;++accepted;
    receipt(id,true,"accepted");result(id,p);health();
}
void enqueue_error(bool short_packet){static Work error{};error.kind=short_packet?3:4;error.size=0;if(xQueueSend(queue,&error,0)!=pdTRUE)++queue_drops;}
void mqtt_event(void*,esp_event_base_t,int32_t event_id,void* arg) {
    auto* e=static_cast<esp_mqtt_event_handle_t>(arg);
    static Work assembly{};static size_t used=0;static bool assembling=false,dropping=false;static int64_t started=0;
    if(event_id==MQTT_EVENT_CONNECTED){mqtt_online=true;esp_mqtt_client_subscribe(client,kControl,1);esp_mqtt_client_subscribe(client,kWindow,1);presence(true);static Work h{};h.kind=5;xQueueSend(queue,&h,0);return;}
    if(event_id==MQTT_EVENT_DISCONNECTED){mqtt_online=false;if(assembling){enqueue_error(true);assembling=false;used=0;}return;}
    if(event_id!=MQTT_EVENT_DATA)return;
    if(assembling&&esp_timer_get_time()-started>2000000){enqueue_error(true);assembling=false;dropping=true;used=0;}
    if(e->current_data_offset==0) {
        if(assembling)enqueue_error(true);
        used=0;assembling=false;dropping=false;started=esp_timer_get_time();
        const bool is_window=e->topic_len==int(std::strlen(kWindow))&&!std::memcmp(e->topic,kWindow,e->topic_len);
        const bool is_control=e->topic_len==int(std::strlen(kControl))&&!std::memcmp(e->topic,kControl,e->topic_len);
        if((!is_window&&!is_control)||e->total_data_len<0){dropping=true;return;}
        assembly.kind=is_window?2:1;assembly.size=size_t(e->total_data_len);
        if((is_window&&assembly.size!=mct::kPacketBytes)||(is_control&&assembly.size>1024)) {
            // Preserve a short window header for a correlated untrusted rejection.
            if(is_window&&assembly.size>=64&&assembly.size<mct::kPacketBytes){}
            else {if(is_window)enqueue_error(assembly.size<mct::kPacketBytes);dropping=true;return;}
        }
        assembling=true;
    }
    if(dropping)return;
    if(!assembling||e->current_data_offset<0||size_t(e->current_data_offset)!=used||e->data_len<0||used+size_t(e->data_len)>assembly.size||assembly.size>sizeof(assembly.bytes)) {
        enqueue_error(true);assembling=false;dropping=true;used=0;return;
    }
    std::memcpy(assembly.bytes+used,e->data,size_t(e->data_len));used+=size_t(e->data_len);
    if(used==assembly.size){if(xQueueSend(queue,&assembly,0)!=pdTRUE)++queue_drops;assembling=false;used=0;}
}
void worker(void*) {
    static Work w{};
    for(;;) {
        if(xQueueReceive(queue,&w,pdMS_TO_TICKS(1000))==pdTRUE) {
            xSemaphoreTake(engine_lock,portMAX_DELAY);
            if(w.kind==1)control(w.bytes,w.size);else if(w.kind==2)packet(w.bytes,w.size);
            else if(w.kind==3){++incomplete;++rejected;health();}else if(w.kind==4){++corrupted;++rejected;health();}else health();
            xSemaphoreGive(engine_lock);
        } else if(mqtt_online){xSemaphoreTake(engine_lock,portMAX_DELAY);health();xSemaphoreGive(engine_lock);}
    }
}
struct Config {char ssid[33],password[65],host[128],user[65],mqtt_password[65];uint32_t port;};
Config config{};
bool load_config() {
    nvs_handle_t n;if(nvs_open("mct462",NVS_READONLY,&n)!=ESP_OK)return false;
    size_t size=sizeof(config);const auto err=nvs_get_blob(n,"network",&config,&size);nvs_close(n);
    return err==ESP_OK&&size==sizeof(config)&&config.ssid[0]&&config.host[0]&&config.port>0&&config.port<=65535;
}
void wifi_event(void*,esp_event_base_t base,int32_t id,void*) {
    if(base==WIFI_EVENT&&id==WIFI_EVENT_STA_START){esp_wifi_connect();}
    else if(base==WIFI_EVENT&&id==WIFI_EVENT_STA_DISCONNECTED){wifi_online=false;wifi_reconnect_due=true;}
    else if(base==IP_EVENT&&id==IP_EVENT_STA_GOT_IP){wifi_online=true;wifi_reconnect_due=false;}
}
void network() {
    if(!load_config())return;
    ESP_ERROR_CHECK(esp_netif_init());ESP_ERROR_CHECK(esp_event_loop_create_default());esp_netif_create_default_wifi_sta();
    wifi_init_config_t init=WIFI_INIT_CONFIG_DEFAULT();ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT,ESP_EVENT_ANY_ID,&wifi_event,nullptr));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT,IP_EVENT_STA_GOT_IP,&wifi_event,nullptr));
    wifi_config_t wifi{};std::memcpy(wifi.sta.ssid,config.ssid,std::strlen(config.ssid));std::memcpy(wifi.sta.password,config.password,std::strlen(config.password));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA,&wifi));ESP_ERROR_CHECK(esp_wifi_start());
    static char uri[180],offline[240];std::snprintf(uri,sizeof(uri),"mqtt://%s:%lu",config.host,static_cast<unsigned long>(config.port));
    std::snprintf(offline,sizeof(offline),"{\"online\":false,\"execution\":\"esp32\",\"device_id\":\"%s\"}",board_id);
    esp_mqtt_client_config_t cfg{};cfg.broker.address.uri=uri;cfg.credentials.client_id=board_id;
    if(config.user[0]) { cfg.credentials.username=config.user; }
    if(config.mqtt_password[0]) { cfg.credentials.authentication.password=config.mqtt_password; }
    cfg.session.keepalive=5;cfg.session.last_will.topic="mct462/v2/status";cfg.session.last_will.msg=offline;cfg.session.last_will.msg_len=std::strlen(offline);cfg.session.last_will.qos=1;cfg.session.last_will.retain=1;
    cfg.network.reconnect_timeout_ms=1000;cfg.buffer.size=2048;cfg.buffer.out_size=4096;cfg.task.stack_size=6144;
    client=esp_mqtt_client_init(&cfg);ESP_ERROR_CHECK(esp_mqtt_client_register_event(client,MQTT_EVENT_ANY,&mqtt_event,nullptr));ESP_ERROR_CHECK(esp_mqtt_client_start(client));
}
void board_record() {
    esp_chip_info_t chip{};esp_chip_info(&chip);uint32_t flash=0;esp_flash_get_size(nullptr,&flash);
    cJSON* o=object();field(o,"type","board");field(o,"execution","esp32");field(o,"board_id",board_id);field(o,"chip_model","ESP32");number(o,"chip_revision",chip.revision);number(o,"cores",chip.cores);
    number(o,"cpu_mhz",esp_rom_get_cpu_ticks_per_us());number(o,"flash_bytes",flash);number(o,"free_heap",esp_get_free_heap_size());number(o,"arena_bytes",mct::kArenaBytes);
    field(o,"idf_version",esp_get_idf_version());field(o,"model_sha256",MCT_MODEL_SHA);field(o,"normalization_sha256",MCT_NORM_SHA);field(o,"firmware_elf_sha256",firmware_sha);serial_json(o);cJSON_Delete(o);
}
void parity(bool golden=false) {
    xSemaphoreTake(engine_lock,portMAX_DELAY);
    if(active&&!ended){cJSON* o=object();field(o,"type","error");field(o,"reason","active_run");serial_json(o);cJSON_Delete(o);xSemaphoreGive(engine_lock);return;}
    board_record();mct::Prediction p{};
    for(int i=0;i<10;++i){mct::predict(golden?golden_raw[0]:parity_raw_windows[0],p);vTaskDelay(1);}
    cJSON* begin=object();field(begin,"type",golden?"golden_begin":"parity_begin");number(begin,"windows",golden?10:20);number(begin,"warmup_windows",10);serial_json(begin);cJSON_Delete(begin);
    for(int i=0;i<(golden?10:20);++i) {
        const bool ok=mct::predict(golden?golden_raw[i]:parity_raw_windows[i],p,feature_work);
        cJSON* o=object();field(o,"type",golden?"golden_window":"parity_window");number(o,"index",i);cJSON_AddBoolToObject(o,"ok",ok);
        if(!golden)field(o,"window_id",parity_window_ids[i]);
        if(ok){cJSON* array=cJSON_CreateArray();for(float f:feature_work)cJSON_AddItemToArray(array,cJSON_CreateNumber(f));cJSON_AddItemToObject(o,"features",array);
            number(o,"class_index",p.class_index);number(o,"confidence",p.confidence);number(o,"feature_us",p.feature_us);number(o,"normalize_us",p.normalize_us);number(o,"inference_us",p.inference_us);}
        serial_json(o);cJSON_Delete(o);vTaskDelay(1);
    }
    cJSON* end=object();field(end,"type",golden?"golden_end":"parity_end");number(end,"free_heap",esp_get_free_heap_size());number(end,"low_water_heap",heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT));number(end,"largest_free_block",heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));serial_json(end);cJSON_Delete(end);xSemaphoreGive(engine_lock);
}
bool copy_string(cJSON* obj,const char* key,char* dest,size_t capacity,bool required=true){const char* v=str(obj,key);if(!v){if(required)return false;dest[0]=0;return true;}if(std::strlen(v)>=capacity)return false;std::strcpy(dest,v);return true;}
void configure(const char* text) {
    cJSON* o=cJSON_Parse(text);Config next{};
    const bool ok=cJSON_IsObject(o)&&fields_unique(o)&&copy_string(o,"ssid",next.ssid,sizeof(next.ssid))&&copy_string(o,"password",next.password,sizeof(next.password))&&copy_string(o,"host",next.host,sizeof(next.host))&&copy_string(o,"username",next.user,sizeof(next.user),false)&&copy_string(o,"mqtt_password",next.mqtt_password,sizeof(next.mqtt_password),false)&&integer(o,"port",next.port)&&next.port>0&&next.port<=65535;
    cJSON_Delete(o);if(!ok)return;
    nvs_handle_t n;if(nvs_open("mct462",NVS_READWRITE,&n)!=ESP_OK)return;
    const auto status=nvs_set_blob(n,"network",&next,sizeof(next));const auto committed=nvs_commit(n);nvs_close(n);
    if(status==ESP_OK&&committed==ESP_OK){cJSON* reply=object();field(reply,"type","configuration_saved");serial_json(reply);cJSON_Delete(reply);vTaskDelay(pdMS_TO_TICKS(200));esp_restart();}
}
void serial_task(void*) {
    uart_config_t uart{};uart.baud_rate=115200;uart.data_bits=UART_DATA_8_BITS;uart.parity=UART_PARITY_DISABLE;uart.stop_bits=UART_STOP_BITS_1;uart.flow_ctrl=UART_HW_FLOWCTRL_DISABLE;uart.source_clk=UART_SCLK_DEFAULT;
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_0,&uart));ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0,2048,0,0,nullptr,0));
    char line[1024];size_t used=0;uint8_t byte;
    for(;;)if(uart_read_bytes(UART_NUM_0,&byte,1,pdMS_TO_TICKS(100))>0) {
        if(byte=='\r')continue;
        if(byte=='\n') {
            line[used]=0;used=0;
            if(!std::strcmp(line,"BOARD"))board_record();
            else if(!std::strcmp(line,"PARITY"))parity();
            else if(!std::strcmp(line,"GOLDEN"))parity(true);
            else if(!std::strncmp(line,"CONFIG ",7))configure(line+7);
            else if(!std::strncmp(line,"OUTAGE ",7)) {const int seconds=std::atoi(line+7);if(seconds>0&&seconds<=60&&client){forced_outage_until=esp_timer_get_time()+int64_t(seconds)*1000000;esp_wifi_disconnect();}}
        } else if(used<sizeof(line)-1)line[used++]=char(byte);else used=0;
    }
}
}

extern "C" void app_main() {
    serial_lock=xSemaphoreCreateMutex();engine_lock=xSemaphoreCreateMutex();queue=xQueueCreate(2,sizeof(Work));
    if(!serial_lock||!engine_lock||!queue)abort();
    uint8_t mac[6];ESP_ERROR_CHECK(esp_read_mac(mac,ESP_MAC_WIFI_STA));std::snprintf(board_id,sizeof(board_id),"esp32-%02x%02x%02x%02x%02x%02x",mac[0],mac[1],mac[2],mac[3],mac[4],mac[5]);
    const auto* desc=esp_app_get_description();for(int i=0;i<32;++i)std::snprintf(firmware_sha+i*2,3,"%02x",desc->app_elf_sha256[i]);
    if(!mct::model_init()){cJSON* o=object();field(o,"type","fatal");field(o,"reason","TFLM initialization failed");serial_json(o);cJSON_Delete(o);return;}
    board_record();const auto nvs_status=nvs_flash_init();
    if(nvs_status!=ESP_OK){cJSON* o=object();field(o,"type","fatal");field(o,"reason","NVS init failed; explicit maintenance required, not erased automatically");serial_json(o);cJSON_Delete(o);return;}
    xTaskCreate(worker,"mct_worker",8192,nullptr,5,nullptr);
    // Boot does not run parity implicitly; the capture tool requests a fresh exact run.
    xTaskCreate(serial_task,"mct_serial",8192,nullptr,4,nullptr);
    network();
    for(;;){if(wifi_reconnect_due&&esp_timer_get_time()>=forced_outage_until){wifi_reconnect_due=false;esp_wifi_connect();}vTaskDelay(pdMS_TO_TICKS(200));}
}
