## About

This project is an attempt to fix an issue where my 13 year old dellu2414h flickers when daisychain(DP1.2) is enabled

https://www.youtube.com/watch?v=ZaS5HUK-wPY

I currently have 3 of these monitors, but one has been disassembled for the purpose of extracting the firmware from the PCB board. All three units are REV A00. 
Although a firmware patch was introduced in REV A03 as a fix, reports suggest that the issue still persists.

## Documentation

Currently most of the findings are AI generated under docs/AI/. I plan to rewrite the documentation manually in the future.

## Obtaining the firmware

According to the PCB datasheet, U7 and U23 are the chips capable of storing firmware.
I physically inspected the PCB and found the chips which are marked with red on the image.

<img width="200" alt="image" src="https://github.com/user-attachments/assets/1be893f4-c943-4e4d-b8c2-64301dd69b9d" />

<img width="300" alt="labeled_pcb" src="https://github.com/user-attachments/assets/3a68714e-9e4f-4744-9c03-076343e09356" />


Both chips run on 3.3V, so I asked ChatGPT for a compatible programmer. It suggested a CH341A.

<img width="100" alt="image" src="https://github.com/user-attachments/assets/5b9356b7-0bd8-46ca-806d-be96bffc5d81" />

This programmer has a known issue where despite the specs claiming to be 3.3V, some pins emit 5V, potentially damaging the target chip. If you're comfortable with soldering, modding the device to output 3.3V is a solid option. The newer iterations of this CH341A is known to have fixed this issue, so another option would be to purchase one online and cross your fingers that it works.

I tried purchasing one on amazon(Japan) that looked decent but received a packet that only contained the receipt.
Do not buy these devices from amazon, they are overpriced and scammy.

<img width="200" alt="image" src="https://github.com/user-attachments/assets/7c8088b4-5c54-486e-9e54-97a4fc42da6d" />

### XTW100 Programmer

This is a successor of the CH341A that doesn't suffer from the same issue. Surpsingly, AI did not recommend me this one, but my Chinese friends did.

Purchase link: [AliExpress](https://ja.aliexpress.com/item/1005005336229049.html)

<img width="500" alt="XTW100 Programmer" src="https://github.com/user-attachments/assets/53498335-8830-44c1-abcb-462a1f2386ef" />

You must select the image marked with the red circle. Other images will results in different products.

**XTW100 Client and usb driver**

- Website: [XTW100 Mini Programmer Usage and Tests](https://www.onetransistor.eu/2024/09/xtw100-mini-programmer-usage-and-tests.html?utm_source=chatgpt.com)
- Client Software: [XTW100PRO_English](https://extra.onetransistor.eu/download/software/XTW100PRO_English.zip)
- usbdriver installer: [Zadig](https://zadig.akeo.ie/)

Some of the texts in the client have not been translated to English, so they show up as garbled up text in my Japanese OS. I used AI to extract the raw text from the resource section of the binary and create a table matching the garbled up text and readable Chinese. I purposely left the Chinese text untranslated for language learning purposes.

**XTW100 Firmware**

I'm not sure if it's the programmer or a skill issue on my end, but the firmware extraction process is extremely inconsistent.
To help with debugging, I decided to extract the firmware for this as well.
According to the blog: [XTW100 Mini Programmer Usage and Tests](https://www.onetransistor.eu/2024/09/xtw100-mini-programmer-usage-and-tests.html?utm_source=chatgpt.com) the firmware chip is read/write protected. I also didn't want to purchase additional hardware anyways, so I decided to search online and found one on [数码之家 (MyDigit)](https://www.mydigit.cn/thread-435009-1-1.html). You need a working account and points(家元) to download the firmware, see below.

### 数码之家(MyDigit)

Chinese message board website for hardware modding

#### Account Creation and Limitations

- Either a referral from an existing user or a one time payment is required to create an account.
- Neither Alipay nor WeChat Pay works out of the box for overseas users:
  - **Alipay:** Requires a Chinese phone number to create an account.
  - **WeChat Pay:** Does not support the required payments using overseas cards.
- Phone number verification is not required for account creation, but is necessary to publish posts.

#### Firmware Download Requirements

- An active MyDigit account.
- 66 points (家元), which can be earned by completing missions on the website.

## Other tools

- multimeter
- logic analyzer
- Ghidra+MCP
- Jupyter+MCP
- ChatGPT Codex 5.6 Sol, from like three generations ago, but hey it works :)
