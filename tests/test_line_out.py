import importlib.util
from pathlib import Path
import signal
import subprocess
import unittest
from unittest.mock import Mock, patch


spec = importlib.util.spec_from_file_location(
    "line_out", Path(__file__).resolve().parents[1] / "desktop/audio/line-out.py",
)
line_out = importlib.util.module_from_spec(spec)
spec.loader.exec_module(line_out)


def pipewire_object(kind, object_id, props=None, **info):
    return {"type": f"PipeWire:Interface:{kind}", "id": object_id,
            "info": {"props": props or {}, **info}}


def analog_node(object_id=5, serial=50, **overrides):
    props = {
        "media.class": "Audio/Sink", "api.alsa.path": line_out.ANALOG_PCM,
        "api.alsa.open.ucm": True, "object.serial": serial,
        "device.id": 4, "card.profile.device": 1, "node.name": "renamed-headphones",
    }
    return pipewire_object("Node", object_id, props | overrides, state="suspended")


def link(link_id, source_port, target_port, target_node=5, state="paused"):
    return pipewire_object("Link", link_id, **{
        "output-node-id": 7, "output-port-id": source_port,
        "input-node-id": target_node, "input-port-id": target_port, "state": state,
    })


def wired_graph():
    return [
        analog_node(),
        pipewire_object("Node", 6, {"node.name": line_out.SINK_NAME}),
        pipewire_object("Node", 7, {"node.name": line_out.PLAYBACK_NAME}),
        pipewire_object("Port", 8, {"audio.channel": "FL"}),
        pipewire_object("Port", 9, {"audio.channel": "FR"}),
        pipewire_object("Port", 10, {"audio.channel": "FL"}),
        pipewire_object("Port", 11, {"audio.channel": "FR"}),
        link(12, 8, 10), link(13, 9, 11),
    ]


class JackModeTests(unittest.TestCase):
    def test_only_line_out_mode_enables_the_sink(self):
        listing = """  ; Item #0 'Jack Unplugged'
  ; Item #1 'Jack Unknown'
  ; Item #2 'Detection in Progress'
  ; Item #3 'Headphone'
  ; Item #4 'Headset'
  ; Item #5 'LineIn Stereo'
  ; Item #6 'LineOut Stereo'
  ; Item #7 'Microphone'
"""
        for index in range(8):
            with self.subTest(index=index), patch.object(line_out.subprocess, "run") as run:
                run.return_value.stdout = f"{listing}  : values={index}\n"
                self.assertEqual(line_out.line_out_selected(), index == 6)

    def test_truncated_mixer_output_is_an_error(self):
        with patch.object(line_out.subprocess, "run") as run:
            run.return_value.stdout = "  ; Item #5 'LineOut Stereo'\n"
            with self.assertRaises(RuntimeError):
                line_out.line_out_selected()

    def test_monitor_handles_split_events_and_periodic_rechecks(self):
        event = b"node hw:sofsoundwire, #87 (2,0,0" + line_out.MODE_EVENT + b"\n"
        monitor = Mock()
        monitor.stdout.read.side_effect = [b"unrelated event\n", event[:25], event[25:], b""]
        with (patch.object(line_out.subprocess, "Popen", return_value=monitor),
              patch.object(line_out.selectors, "DefaultSelector") as selector,
              patch.object(line_out, "LineOut") as controller,
              patch.object(line_out, "stop") as stop):
            controller.return_value.reconcile.return_value = 10
            selector.return_value.__enter__.return_value.select.side_effect = [[], [True], [True], [True], [True]]
            with self.assertRaisesRegex(RuntimeError, "monitor exited"):
                line_out.main()

        self.assertEqual(controller.return_value.reconcile.call_count, 3)
        controller.return_value.close.assert_called_once()
        stop.assert_called_once_with(monitor)
        monitor.stdout.close.assert_called_once()

    def test_monitor_cleans_up_children_on_sigterm(self):
        monitor = Mock()
        previous = signal.getsignal(signal.SIGTERM)
        with (patch.object(line_out.subprocess, "Popen", return_value=monitor),
              patch.object(line_out.selectors, "DefaultSelector") as selector,
              patch.object(line_out, "LineOut") as controller,
              patch.object(line_out, "stop") as stop):
            controller.return_value.reconcile.return_value = 10
            selector.return_value.__enter__.return_value.select.side_effect = (
                lambda _: signal.raise_signal(signal.SIGTERM)
            )
            with self.assertRaises(SystemExit) as exited:
                line_out.main()

        self.assertEqual(exited.exception.code, 0)
        self.assertEqual(signal.getsignal(signal.SIGTERM), previous)
        controller.return_value.close.assert_called_once()
        stop.assert_called_once_with(monitor)
        monitor.stdout.close.assert_called_once()


class GraphTests(unittest.TestCase):
    def test_only_the_native_analog_playback_pcm_is_a_candidate(self):
        speakers = analog_node(6, **{"api.alsa.path": "hw:sofsoundwire,2"})
        bluetooth = pipewire_object("Node", 7, {"media.class": "Audio/Sink", "device.api": "bluez5"})
        raw_pcm = analog_node(8, **{"api.alsa.open.ucm": False})
        microphone = analog_node(9, **{"media.class": "Audio/Source"})
        graph = [speakers, bluetooth, raw_pcm, microphone]
        self.assertEqual(line_out.analog_target(graph), (None, False))
        analog = analog_node()
        self.assertEqual(line_out.analog_target(graph + [analog]), (analog, False))
        self.assertEqual(line_out.analog_target(graph + [analog, analog_node(10)]), (None, False))

    def test_only_an_available_output_route_on_this_pcm_takes_over(self):
        analog = analog_node()
        routes = [
            {"direction": "Input", "available": "yes", "devices": [1]},
            {"direction": "Output", "available": "yes", "devices": [0]},
            {"direction": "Output", "available": "unknown", "devices": [1]},
        ]
        device = pipewire_object("Device", 4, params={"EnumRoute": routes})
        self.assertEqual(line_out.analog_target([analog, device]), (analog, False))
        routes.append({"direction": "Output", "available": "yes", "devices": [1]})
        self.assertEqual(line_out.analog_target([analog, device]), (None, True))

    def test_both_stereo_links_must_reach_the_expected_device(self):
        graph = wired_graph()
        self.assertTrue(line_out.stereo_linked(graph, graph[0]))
        replacements = [None, link(13, 9, 11, state="error"), link(13, 9, 11, target_node=99),
                        link(13, 9, 10), link(13, 8, 10)]
        for replacement in replacements:
            with self.subTest(replacement=replacement):
                modified = graph[:-1] + ([replacement] if replacement else [])
                self.assertFalse(line_out.stereo_linked(modified, graph[0]))
        self.assertFalse(line_out.stereo_linked(graph + [link(14, 8, 10, target_node=99)], graph[0]))
        self.assertFalse(line_out.stereo_linked(
            graph + [pipewire_object("Node", 15, {"node.name": line_out.SINK_NAME})], graph[0]))
        self.assertFalse(line_out.stereo_linked(
            graph + [pipewire_object("Node", 16, {"node.name": line_out.PLAYBACK_NAME})], graph[0]))

    def test_loopback_keeps_wireplumber_in_control_of_app_outputs(self):
        with patch.object(line_out.subprocess, "Popen") as popen:
            line_out.start_line_out(310)
        command = popen.call_args.args[0]
        self.assertEqual(command[command.index("--playback") + 1], "310")
        sink_props = command[command.index("--capture-props") + 1]
        self.assertIn("priority.session = 1000", sink_props)
        self.assertNotIn("priority.driver", sink_props)
        stream_props = command[command.index("--playback-props") + 1]
        self.assertIn("node.dont-fallback = true", stream_props)
        self.assertIn("node.dont-move = true", stream_props)
        self.assertIn("node.passive = true", stream_props)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.controller = line_out.LineOut()
        self.jack = self.enterContext(patch.object(line_out, "line_out_selected", return_value=True))
        self.graph = self.enterContext(patch.object(line_out, "pipewire_graph", return_value=wired_graph()))
        self.start = self.enterContext(patch.object(line_out, "start_line_out"))
        self.start.side_effect = lambda serial: Mock(poll=Mock(return_value=None))
        self.clock = self.enterContext(patch.object(line_out.time, "monotonic", return_value=10))

    def test_repeated_plug_and_unplug_does_not_accumulate_loopbacks(self):
        for cycle in range(100):
            self.jack.return_value = True
            self.assertEqual(self.controller.reconcile(), line_out.RETRY_INTERVAL)
            process = self.controller.process
            self.assertEqual(self.controller.reconcile(), line_out.CHECK_INTERVAL)
            self.assertIs(self.controller.process, process)
            self.jack.return_value = False
            self.assertEqual(self.controller.reconcile(), line_out.CHECK_INTERVAL)
            self.assertIsNone(self.controller.process)
            self.controller.reconcile()
            process.terminate.assert_called_once()
            process.wait.assert_called_once()
            self.assertEqual(self.start.call_count, cycle + 1)
        self.assertEqual(self.graph.call_count, 200)

    def test_missing_target_and_server_outage_recover_without_a_new_plug_event(self):
        self.controller.reconcile()
        process = self.controller.process
        self.graph.return_value = []
        self.assertEqual(self.controller.reconcile(), line_out.RETRY_INTERVAL)
        process.terminate.assert_called_once()
        self.assertIsNone(self.controller.process)
        self.graph.side_effect = subprocess.TimeoutExpired("pw-dump", 5)
        with self.assertLogs(level="WARNING") as logs:
            self.controller.reconcile()
            self.controller.reconcile()
        self.assertEqual(len(logs.output), 1)
        self.graph.side_effect = None
        self.graph.return_value = [analog_node(serial=51)]
        self.controller.reconcile()
        self.start.assert_called_with(51)

    def test_restarts_a_stranded_loopback_after_giving_it_time_to_link(self):
        self.graph.return_value = wired_graph()[:-1]
        self.controller.reconcile()
        process = self.controller.process
        self.clock.return_value += line_out.LINK_TIMEOUT - 1
        self.controller.reconcile()
        process.terminate.assert_not_called()
        self.clock.return_value += 1
        self.controller.reconcile()
        process.terminate.assert_called_once()
        self.assertEqual(self.start.call_count, 2)
        self.graph.return_value = wired_graph()
        self.assertEqual(self.controller.reconcile(), line_out.CHECK_INTERVAL)

    def test_reused_node_id_with_new_serial_replaces_old_route_immediately(self):
        self.controller.reconcile()
        previous = self.controller.process
        self.graph.return_value = [analog_node(serial=70)]
        self.controller.reconcile()
        previous.terminate.assert_called_once()
        self.start.assert_called_with(70)

    def test_exited_child_is_replaced_even_with_the_same_hardware(self):
        self.controller.reconcile()
        previous = self.controller.process
        previous.poll.return_value = 1
        self.controller.reconcile()
        previous.terminate.assert_not_called()
        self.assertEqual(self.start.call_count, 2)

    def test_native_route_removes_the_workaround_after_an_upgrade(self):
        self.controller.reconcile()
        process = self.controller.process
        route = {"direction": "Output", "available": "yes", "devices": [1]}
        self.graph.return_value.append(pipewire_object("Device", 4, params={"EnumRoute": [route]}))
        self.assertEqual(self.controller.reconcile(), line_out.CHECK_INTERVAL)
        process.terminate.assert_called_once()
        self.assertIsNone(self.controller.process)
        self.start.assert_called_once()

    def test_unreadable_jack_removes_the_stale_sink_and_retries(self):
        self.controller.reconcile()
        process = self.controller.process
        self.jack.side_effect = RuntimeError("jack unavailable")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.controller.reconcile(), line_out.RETRY_INTERVAL)
        process.terminate.assert_called_once()
        self.assertIsNone(self.controller.process)
        self.jack.side_effect = None
        self.controller.reconcile()
        self.assertEqual(self.start.call_count, 2)

    def test_unresponsive_child_is_killed_and_reaped(self):
        process = Mock(poll=Mock(return_value=None))
        process.wait.side_effect = [subprocess.TimeoutExpired("pw-loopback", 3), 0]
        line_out.stop(process)
        process.terminate.assert_called_once()
        process.kill.assert_called_once()
        self.assertEqual(process.wait.call_count, 2)


if __name__ == "__main__":
    unittest.main()
