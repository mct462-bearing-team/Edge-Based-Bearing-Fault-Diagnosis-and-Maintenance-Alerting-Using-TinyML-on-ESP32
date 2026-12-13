idf_component_register(SRCS "main.cpp" "features.cpp" "protocol.cpp" "model_runner.cpp"
    INCLUDE_DIRS "." "generated"
    REQUIRES esp_wifi esp_event esp_netif nvs_flash esp_timer spi_flash app_update esp_driver_uart)
target_compile_features(${COMPONENT_LIB} PRIVATE cxx_std_17)
target_compile_options(${COMPONENT_LIB} PRIVATE -ffp-contract=off -fno-fast-math)
