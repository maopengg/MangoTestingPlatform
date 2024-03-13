import requests

url = "http://127.0.0.1:8000/system/socket/all/user/list"

payload = {}
headers = {
  'Authorization': 'example-token'
}

response = requests.request("GET", url, headers=headers, data=payload)

print(response.text)
