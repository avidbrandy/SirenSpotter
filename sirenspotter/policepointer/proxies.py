from sirenspotter.settings import proxy_username, proxy_password

from multiprocessing import Queue
from requests.exceptions import ProxyError, InvalidURL
from urllib3.exceptions import LocationParseError

import os
import random
import requests
import time


def getallproxies(force_update=False, resetcooldowns=False) -> list:
    
    if 'proxy_ips' in os.environ.keys() and force_update == False:
        if resetcooldowns:
            ips = os.environ['proxy_ips'].split(',')
            for i, proxy in enumerate(ips):
                ip = proxy.split(':')[0]
                port = proxy.split(':')[1]
                ips[i] = ':'.join([ip, port, '0'])
            os.environ['proxy_ips'] = ','.join(ips)
        else:
            ips = os.environ['proxy_ips'].split(',')
    else:
        url = f'https://blazingseollc.com/proxy/dashboard/api/export/4/all/{proxy_username}/{proxy_password}/list.csv'
        response = requests.get(url)

        ips = [':'.join(ip_port.split(':')[0:2])+':0' for ip_port in str(response.content)[2:].split('\\n')]
        random.shuffle(ips)
        os.environ['proxy_ips'] = ','.join(ips)
        os.environ['proxy_rotation'] = '0'
    
    # shuffle the list of ips any time we start a new iteration through them all
    if os.environ['proxy_rotation'] == '0':
        random.shuffle(ips)
        os.environ['proxy_ips'] = ','.join(ips)
        
    # returns list of ip:port
    return ips


def getproxy() -> dict:
    
    # proxies automatically cycle through using rotation (os.environ['proxy_rotation'])
    ips = getallproxies()

    rotation = int(os.environ['proxy_rotation'])
       
    ip = ips[rotation].split(':')[0]
    port = ips[rotation].split(':')[1]
    cooldown = int(ips[rotation].split(':')[2])
    # if proxy server is marked for cooldown, reduce the wait by the number of proxies that have run since last check
    if cooldown:
        cooldown -= len(ips)
        if cooldown < 0:
            cooldown = '0'
        ips[rotation] = ':'.join([ip, port, str(cooldown)])
        os.environ['proxy_ips'] = ','.join(ips)
    rotation += 1
    # if we reach the end of the list we go back to the first proxy
    if rotation == len(ips):
        rotation = 0
    os.environ['proxy_rotation'] = str(rotation)
    # if we're on cooldown, cycle to next one
    if cooldown:
        proxy = getproxy()
        return proxy

    # this is for when using username/password authentication
#    http = f'http://{proxy_username}:{proxy_password}@{ip}:{port}'
#    https = f'http://{proxy_username}:{proxy_password}@{ip}:{port}'
#    ftp = f'ftp://{proxy_username}:{proxy_password}@{ip}:{port}'

    # this is for ip whitelisting
    http = f'http://{ip}:{port}'
    https = f'http://{ip}:{port}'
    ftp = f'ftp://{ip}:{port}'

    proxy = {'http': http,
             'https': https,
             'ftp': ftp}
    return proxy


def get_url(*args, **kwargs):

    # arguments are:
    # url - str
    # proxy - dict{'http':'', 'https:'', 'ftp':''}
    # q - multiprocessing.Queue()
    # params - request params
    # headers - request headers
    if args:
        for arg in args:
            if type(arg) == str and arg[0:4] == 'http':
                url = arg
            elif type(arg) == dict and 'http' in arg.keys():
                proxy = arg
            elif type(arg) == Queue:
                q = arg        
    if kwargs:
        if 'url' in kwargs.keys():
            url = kwargs.pop("url")
        if "proxy" in kwargs.keys():
            proxy = kwargs.pop("proxy")
        if "q" in kwargs.keys():
            q = kwargs.pop("q")
        if "params" in kwargs.keys():
            params = kwargs.pop("params")
        else:
            params = ''
        if "headers" in kwargs.keys():
            headers = kwargs.pop("headers")
        else:
            headers = ''
    
    # if proxy not provided, obtain one
    if "proxy" not in locals():
        proxy = getproxy()
        
    try:
        response = requests.get(url, headers=headers, params=params, proxies=proxy)

    except InvalidURL:
        print(f"InvalidURL Exception: Removing Proxy {proxy['http']}")
        remove_faulty_proxy(proxy)
        proxy = getproxy()
        time.sleep(5)
        response = requests.get(url, proxies=proxy)
    except LocationParseError:
        print(f"LocationParseError Exception: Removing Proxy {proxy['http']}")
        remove_faulty_proxy(proxy)
        proxy = getproxy()
        response = requests.get(url, proxies=proxy)
    except ProxyError:
        print(f"ProxyError Exception: Removing Proxy {proxy['http']}")
        remove_faulty_proxy(proxy)
        proxy = getproxy()
        response = requests.get(url, proxies=proxy)
    except NameError:
        print(f"NameError Exception: Perhaps you forgot to enter a URL?")

    # if exception, return False
    if "response" not in locals():
        return 0
    # if using a Queue for multiprocessing
    elif "q" in locals():
        if response:
            q.put(response)
        return(q)
    else:        
        return response


def remove_faulty_proxy(proxy):

    proxy_list = os.environ['proxy_ips'].split(',')
    for p in proxy_list:
        if proxy['http'].split('//')[1] in p:
            proxy_list.remove(p)
            break
    os.environ['proxy_ips'] = ','.join(proxy_list)


def setcooldown(proxy, cooldown):
    
    ips = getallproxies()
    
    proxy_ip = proxy['http'].split('@')[1].split(':')[0]
    
    for i, ip in enumerate(ips):
        if proxy_ip == ip.split(':')[0]:
            port = ip.split(':')[1]
            ips[i] = ':'.join([proxy_ip, port, str(cooldown)])
            os.environ['proxy_ips'] = ','.join(ips)
            print(f' Proxy {proxy_ip} cooldown set to {cooldown}')
            return

    print(f'IP address {proxy_ip} not found') 