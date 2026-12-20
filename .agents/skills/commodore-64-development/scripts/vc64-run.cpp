// Run a PRG or CRT in VirtualC64. Capture VIC output and physical RAM after each step.
#include "config.h"
#include "VirtualC64.h"
#include "PRGFile.h"
#include "Memory.h"
#include <chrono>
#include <fstream>
#include <iostream>
#include <thread>

using namespace vc64;
using namespace std::chrono_literals;

static void advance(VirtualC64 &vm, int frames)
{
    for (int i = 0; i < frames; ++i) {
        const auto deadline = std::chrono::steady_clock::now() + 2s;
        // The core sets PAUSED before clearing the previous frame trap.
        // Hold its execution lock while arming the next one.
        vm.suspend();
        vm.finishFrame();
        vm.resume();
        while (!vm.isPaused()) {
            if (std::chrono::steady_clock::now() > deadline)
                throw std::runtime_error("VirtualC64 frame timed out");
            vm.wakeUp();
            std::this_thread::sleep_for(100us);
        }
    }
}

static void capture(VirtualC64 &vm, const std::string &base)
{
    // The machine is paused. Preserve all border pixels and ignore texture alpha.
    std::ofstream image(base + ".ppm", std::ios::binary);
    std::ofstream ram(base + ".ram", std::ios::binary);
    image.exceptions(std::ios::badbit | std::ios::failbit);
    ram.exceptions(std::ios::badbit | std::ios::failbit);
    isize frame, width, height;
    const auto *pixels = vm.videoPort.getTexture(&frame, &width, &height);
    image << "P6\n" << width << " " << height << "\n255\n";
    for (isize i = 0; i < width * height; ++i)
        image.write(reinterpret_cast<const char *>(pixels + i), 3);
    ram.write(reinterpret_cast<const char *>(vm.mem.mem->ram), 65536);
    std::cout << base << "  VIC frame " << frame << "\n";
}

int main(int argc, char **argv) try
{
    if (argc < 6) {
        std::cerr << "Usage: vc64-run ROMDIR pal|ntsc game.prg|game.crt OUTDIR [UDLRF:]FRAMES ...\n";
        return 2;
    }
    const std::filesystem::path roms(argv[1]), game(argv[3]), out(argv[4]);
    const std::string region(argv[2]);
    if (region != "pal" && region != "ntsc") throw std::runtime_error("Expected pal or ntsc");
    const bool cart = game.extension() == ".crt";
    if (!cart && game.extension() != ".prg") throw std::runtime_error("Expected .crt or .prg");
    std::filesystem::create_directories(out);
    VirtualC64 vm;
    vm.launch(&vm, [](const void *, Message) {});
    vm.set(region == "pal" ? ConfigScheme::PAL : ConfigScheme::NTSC);
    for (auto file : {"basic.bin", "char.bin", "kernal.bin"})
        vm.c64.loadRom(roms / file);
    if (cart) vm.expansionPort.attachCartridge(game, false);
    vm.set(Opt::VICII_POWER_SAVE, false);
    vm.powerOn();
    vm.warpOn(1);
    if (!cart) {
        advance(vm, 180);  // Let the stock KERNAL finish the RAM test and reach BASIC.
        vm.c64.flash(PRGFile(game));
        vm.keyboard.autoType("run\n");
    }

    using A = GamePadAction;
    auto &joy = vm.controlPort2.joystick;
    for (int i = 5; i < argc; ++i) {
        const std::string step(argv[i]);
        const auto colon = step.find(':');
        const auto count = step.substr(colon == std::string::npos ? 0 : colon + 1);
        if (count.empty() || count.find_first_not_of("0123456789") != std::string::npos
            || std::stoi(count) < 1) throw std::runtime_error("Bad frame count: " + step);
        joy.trigger(A::RELEASE_XY);
        joy.trigger(A::RELEASE_FIRE);
        if (colon != std::string::npos) {
            for (auto key : step.substr(0, colon)) {
                switch (key) {
                    case 'U': joy.trigger(A::PULL_UP); break;
                    case 'D': joy.trigger(A::PULL_DOWN); break;
                    case 'L': joy.trigger(A::PULL_LEFT); break;
                    case 'R': joy.trigger(A::PULL_RIGHT); break;
                    case 'F': joy.trigger(A::PRESS_FIRE); break;
                    default: throw std::runtime_error("Unknown joystick input: " + step);
                }
            }
        }
        advance(vm, std::stoi(count));
        capture(vm, (out / std::to_string(i - 5)).string());
    }
    return 0;
}
catch (const std::exception &error) {
    std::cerr << "vc64-run: " << error.what() << "\n";
    return 1;
}
