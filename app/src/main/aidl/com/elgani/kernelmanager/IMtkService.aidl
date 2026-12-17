// File: src/main/aidl/com/elgani/kernelmanager/IMtkService.aidl
package com.elgani.kernelmanager;

interface IMtkService {
    String readNode(String path);
    boolean writeNode(String path, String value);
    boolean nodeExists(String path);
    List<String> listDirectories(String path);
}